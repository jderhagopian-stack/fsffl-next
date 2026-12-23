from __future__ import annotations

from datetime import UTC, datetime
import hashlib
import importlib.metadata
import json
import os
import platform
from typing import Callable, Literal

from fsffl.analytics.league import LeagueAnalyticsView, build_league_analytics_view
from fsffl.analytics.models import (
    AnalyticsContext,
    AnalyticsWarning,
    AnalyticsWarningKind,
    ModelLineageEntry,
)
from fsffl.analytics.team import TeamAnalyticsView, build_team_analytics_view
from fsffl.forecast.omission import OmissionPace
from fsffl.forecast import (
    PROVISIONAL_POSITION_FLOOR_SOURCE,
    attach_provisional_position_floor_forecasts,
)
from fsffl.forecast.models import ForecastHorizon, ForecastObservation
from fsffl.memory_attribution import log_object_graph, sample_rss_phase
from fsffl.state.draft_order_policy import resolve_draft_order_policy
from fsffl.state.models import FrozenModel, LeagueState
from fsffl.team_utility import (
    LeagueScoringDispersionDiagnostic,
    OptimizedTeamLineup,
    RegularSeasonSimulationResult,
    TeamUtilityVector,
    WeeklyTeamScoringDistribution,
    assemble_team_utility_vector,
    build_bye_aware_weekly_team_scoring_panel,
    build_league_relative_position_strengths,
    build_regular_season_simulation_input,
    build_scoring_dispersion_diagnostic,
    current_season_matchups_from_league_state,
    classify_calculated_competitive_state,
    derive_league_relative_competitive_state_policy,
    optimize_team_lineup,
    resolved_playoff_rules_from_league_state,
    simulate_regular_season,
)
from fsffl.team_utility.simulation import (
    NUMPY_PCG64_BATCHED_GAUSS_V1,
    PYTHON_RANDOM_GAUSS_V1,
)
from fsffl.team_utility.utility import CalculatedCompetitiveState

def _scenario_dependency_fingerprint(*parts: object) -> str:
    encoded = json.dumps(
        parts,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


LIVE_SIMULATION_MODEL_VERSION = "next18-live-simulation-analytics-v19:native-participation-ros:progressive-selective-scenarios-v1:replayable-multiverse-v1:governed-standard-draft-order-fallback:team-origin-pick-slots:common-world-counterfactual-coordinate:finish-seed-bye-outputs:current-season-factual-baseline:playoff-week-scoring:league-configured-postseason:sleeper-basic-settings-fallback"
EXPERIMENTAL_NUMPY_SIMULATION_MODEL_VERSION = "next18-live-simulation-analytics-v19:native-participation-ros:numpy-pcg64-batched-gauss-v1:progressive-selective-scenarios-v1:replayable-multiverse-v1:governed-standard-draft-order-fallback:team-origin-pick-slots:common-world-counterfactual-coordinate:finish-seed-bye-outputs:current-season-factual-baseline:playoff-week-scoring:league-configured-postseason:sleeper-basic-settings-fallback"


def _simulation_rng_from_environment(environment: dict[str, str]) -> tuple[str, int | None]:
    protocol = environment.get("FSFFL_SIMULATION_RNG_PROTOCOL", PYTHON_RANDOM_GAUSS_V1).strip()
    if protocol == PYTHON_RANDOM_GAUSS_V1:
        raw_batch_size = environment.get("FSFFL_SIMULATION_RNG_BATCH_SIZE", "").strip()
        if raw_batch_size:
            raise ValueError("FSFFL_SIMULATION_RNG_BATCH_SIZE requires the NumPy protocol")
        return protocol, None
    if protocol == NUMPY_PCG64_BATCHED_GAUSS_V1:
        raw_batch_size = environment.get("FSFFL_SIMULATION_RNG_BATCH_SIZE", "500").strip()
        try:
            batch_size = int(raw_batch_size)
        except ValueError as exc:
            raise ValueError("FSFFL_SIMULATION_RNG_BATCH_SIZE must be an integer") from exc
        if not 1 <= batch_size <= 50_000:
            raise ValueError("FSFFL_SIMULATION_RNG_BATCH_SIZE must be between 1 and 50000")
        return protocol, batch_size
    raise ValueError(f"unsupported FSFFL_SIMULATION_RNG_PROTOCOL: {protocol}")


_CONFIGURED_SIMULATION_RNG = _simulation_rng_from_environment(dict(os.environ))


def configured_simulation_rng() -> tuple[str, int | None]:
    """Return the process-start RNG protocol; deployment changes require a restart."""

    return _CONFIGURED_SIMULATION_RNG


def configured_simulation_model_version() -> str:
    protocol, _ = configured_simulation_rng()
    model_version = simulation_model_version_for_rng_protocol(protocol)
    return f"{model_version}:{configured_simulation_cache_identity()}"


def simulation_artifact_model_version(result: object) -> str:
    protocol = getattr(result, "rng_protocol", None)
    model_version = simulation_model_version_for_rng_protocol(protocol)
    if protocol == PYTHON_RANDOM_GAUSS_V1:
        runtime = str(getattr(result, "rng_runtime_version", ""))
        if runtime == "legacy-unrecorded":
            # Preserve lookup compatibility for pre-identity Python artifacts.
            return model_version
        if not runtime.startswith("python-"):
            return f"{model_version}:invalid-runtime-identity"
        return (
            f"{model_version}:{protocol};batch=None;"
            f"count={getattr(result, 'simulation_count', None)};"
            f"seed={getattr(result, 'seed', None)};runtime={runtime}"
        )
    runtime = str(getattr(result, "rng_runtime_version", ""))
    numpy_runtime, separator, python_runtime = runtime.partition(";")
    if not separator or not numpy_runtime.startswith("numpy-") or not python_runtime.startswith("python-"):
        return f"{model_version}:invalid-runtime-identity"
    identity = (
        f"{protocol};batch={getattr(result, 'rng_batch_size', None)};"
        f"count={getattr(result, 'simulation_count', None)};seed={getattr(result, 'seed', None)};"
        f"runtime={python_runtime};{numpy_runtime}"
    )
    return f"{model_version}:{identity}"


def simulation_matches_configured_rng(result: object) -> bool:
    """Reject durable Simulation created for another process RNG/runtime config."""

    protocol, batch_size = configured_simulation_rng()
    if getattr(result, "rng_protocol", None) != protocol:
        return False

    if protocol == PYTHON_RANDOM_GAUSS_V1:
        if getattr(result, "rng_batch_size", None) is not None:
            return False
        runtime_version = f"python-{platform.python_version()}"
        bit_generator = "python-random-mt19937"
        draw_layout = "trial-major;compiled-schedule-major;home-away-v1"
        seed_derivation = "python-regular-root-seed-v1;python-playoff-xor-0x5F3759DF-v1"
    else:
        if (
            getattr(result, "simulation_count", None) != 50_000
            or getattr(result, "seed", None) != 20260905
            or getattr(result, "rng_batch_size", None) != batch_size
        ):
            return False
        runtime_version = (
            f"numpy-{importlib.metadata.version('numpy')};python-{platform.python_version()}"
        )
        bit_generator = "PCG64"
        draw_layout = "batch-major;trial-major;compiled-schedule-major;home-away-v1"
        seed_derivation = "pcg64-regular-root-seed-v1;python-playoff-xor-0x5F3759DF-v1"

    # Pre-protocol legacy artifacts did not record a replay identity. Continue to
    # accept those only on the legacy path; experimental results must be explicit.
    if protocol == PYTHON_RANDOM_GAUSS_V1 and getattr(result, "rng_runtime_version", None) == "legacy-unrecorded":
        return True
    return bool(
        getattr(result, "rng_runtime_version", None) == runtime_version
        and getattr(result, "rng_bit_generator", None) == bit_generator
        and getattr(result, "rng_draw_dtype", None) == "float64"
        and getattr(result, "rng_draw_layout", None) == draw_layout
        and getattr(result, "rng_seed_derivation", None) == seed_derivation
    )


def configured_simulation_cache_identity() -> str:
    protocol, batch_size = configured_simulation_rng()
    runtime = f"python-{platform.python_version()}"
    if protocol == NUMPY_PCG64_BATCHED_GAUSS_V1:
        runtime += f";numpy-{importlib.metadata.version('numpy')}"
    return (
        f"{protocol};batch={batch_size};count=50000;seed=20260905;"
        f"runtime={runtime}"
    )


def simulation_model_version_for_rng_protocol(rng_protocol: str) -> str:
    if rng_protocol == PYTHON_RANDOM_GAUSS_V1:
        return LIVE_SIMULATION_MODEL_VERSION
    if rng_protocol == NUMPY_PCG64_BATCHED_GAUSS_V1:
        return EXPERIMENTAL_NUMPY_SIMULATION_MODEL_VERSION
    raise ValueError(f"unsupported Simulation RNG protocol: {rng_protocol}")


class ScenarioSimulationPreparation(FrozenModel):
    """Compact baseline inputs safe for dependency-proven alternate-State reuse."""

    source_state_id: str
    structure_fingerprint: str
    forecast_fingerprint: str
    scoring_panel_weeks: tuple[int, ...]
    lineups: tuple[OptimizedTeamLineup, ...]
    forward_weekly_scoring: tuple[WeeklyTeamScoringDistribution, ...]
    model_version: str = "next4-scenario-preparation-v1"

    def lineup_map(self) -> dict[str, OptimizedTeamLineup]:
        return {item.team_id: item for item in self.lineups}


class LiveSimulationAnalyticsResult(FrozenModel):
    """NEXT-7 views backed by authoritative NEXT-4 simulation outcomes."""

    league_view: LeagueAnalyticsView
    team_views: tuple[TeamAnalyticsView, ...]
    simulation_result: RegularSeasonSimulationResult
    scoring_dispersion_diagnostic: LeagueScoringDispersionDiagnostic | None
    scenario_preparation: ScenarioSimulationPreparation | None = None
    model_version: str = LIVE_SIMULATION_MODEL_VERSION


def simulation_forecast_dependency_fingerprint(
    forecasts: tuple[ForecastObservation, ...],
    *,
    forecast_model_version: str,
) -> str:
    return _scenario_dependency_fingerprint(
        forecast_model_version,
        tuple(
            item.model_dump(mode="json")
            for item in sorted(
                forecasts,
                key=lambda item: (
                    item.player_id,
                    item.horizon.value,
                    item.metric.value,
                    item.as_of.isoformat(),
                    item.source,
                    item.model_version,
                ),
            )
        ),
    )


def simulation_structure_dependency_fingerprint(league_state: LeagueState) -> str:
    """Fingerprint global Simulation dependencies while excluding bounded rosters/picks."""

    return _scenario_dependency_fingerprint(
        league_state.as_of.isoformat(),
        league_state.league.model_dump(mode="json"),
        tuple(sorted(team.team_id for team in league_state.teams)),
        tuple(
            (team_state.team_id, team_state.max_points_for)
            for team_state in sorted(
                league_state.team_states,
                key=lambda item: item.team_id,
            )
        ),
        tuple(
            (
                player.player_id,
                player.position.value,
                player.nfl_team,
            )
            for player in sorted(league_state.players, key=lambda item: item.player_id)
        ),
        tuple(item.model_dump(mode="json") for item in league_state.matchups),
        *([tuple(g.model_dump(mode="json") for g in league_state.winners_bracket)] if league_state.winners_bracket else []),
        league_state.completed_through_week,
        tuple(item.model_dump(mode="json") for item in league_state.nfl_team_byes),
        tuple(
            item.model_dump(mode="json")
            for item in league_state.player_week_availability
        ),
        tuple(
            item.model_dump(mode="json")
            for item in league_state.draft_order_policies
        ),
    )


def scoring_weeks(league_state: LeagueState):
    """One schedule for the weekly panel and its bench sensitivity check."""
    _completed_matchups, remaining_matchups = current_season_matchups_from_league_state(
        league_state
    )
    fantasy_weeks = tuple(sorted({matchup.week for matchup in remaining_matchups}))
    playoff_rules = resolved_playoff_rules_from_league_state(league_state)
    playoff_weeks = (
        playoff_rules.round_weeks
        if (
            playoff_rules is not None
            and playoff_rules.simulation_unavailability_reason() is None
        )
        else ()
    )
    from fsffl.state.postseason import verified_path
    factual_path = verified_path(league_state, playoff_rules)
    if factual_path:
        playoff_weeks = tuple(w for w in playoff_weeks if w > (league_state.completed_through_week or 0))
    return fantasy_weeks, playoff_weeks, factual_path


def build_live_simulation_analytics(
    league_state: LeagueState,
    *,
    forecasts: tuple[ForecastObservation, ...],
    forecast_model_version: str,
    forecast_horizon: ForecastHorizon = ForecastHorizon.SEASON,
    forecast_as_of: datetime | None = None,
    display_forecasts: tuple[ForecastObservation, ...] = (),
    postseason_bench_gaps: tuple[str, ...] = (),
    bench_checks: tuple[OmissionPace, ...] = (),
    simulation_count: int = 50_000,
    seed: int = 20260905,
    rng_protocol: Literal[
        "python-random-gauss-v1", "numpy-pcg64-batched-gauss-v1"
    ] = PYTHON_RANDOM_GAUSS_V1,
    rng_batch_size: int | None = None,
    generated_at: datetime | None = None,
    cooperative_yield: Callable[[], object] | None = None,
    scenario_reuse: ScenarioSimulationPreparation | None = None,
    affected_team_ids: frozenset[str] | None = None,
    reuse_simulation_result: RegularSeasonSimulationResult | None = None,
) -> LiveSimulationAnalyticsResult:
    """Run Forecast -> week-specific NEXT-4 Simulation -> NEXT-7.

    Canonical NFL bye state is consumed from State authority. NEXT-4 re-optimizes
    every fantasy roster when canonical weekly availability actually changes.
    Identical no-bye/identical-bye lineup states are reused rather than recomputed.
    Season forecast means are still decomposed to equal active-NFL-game means as
    a provisional bridge, while weekly scoring variance comes from the independently
    calibrated NEXT-2 weekly-volatility model. Calculated competitive state is a
    Team Utility interpretation of the completed Simulation distribution, never a
    replacement for or adjustment to Simulation itself.

    The attached scoring-dispersion diagnostic is read-only. It separates the
    between-team weekly scoring signal from ordinary within-week scoring noise so
    forecast-compression calibration can target the earliest authoritative cause.
    """

    evaluation_as_of = forecast_as_of or league_state.as_of
    if evaluation_as_of.tzinfo is None or evaluation_as_of < league_state.as_of:
        raise ValueError("Simulation evaluation cutoff cannot precede canonical State")
    if forecast_horizon not in (ForecastHorizon.SEASON, ForecastHorizon.REST_OF_SEASON):
        raise ValueError("unsupported Simulation forecast horizon")
    incomplete_teams = frozenset()
    if bench_checks and forecast_horizon != ForecastHorizon.REST_OF_SEASON:
        raise ValueError("Bench coverage checks require exact current ROS")
    if forecast_horizon == ForecastHorizon.REST_OF_SEASON:
        if league_state.completed_through_week is None or not 0 <= league_state.completed_through_week < 18:
            raise ValueError("ROS Simulation requires a known, incomplete NFL season boundary")
        from fsffl.forecast.in_season_orchestration import canonical_week_window
        from fsffl.forecast.models import ForecastMetric
        start = canonical_week_window(league_state.league.season, league_state.completed_through_week + 1)[0]
        end = canonical_week_window(league_state.league.season, 18)[1]
        from .simulation_forecasts import missing_active_ids, postseason_bench_gap_teams
        missing = missing_active_ids(league_state, {f.player_id for f in forecasts})
        if missing or postseason_bench_gaps or bench_checks:
            from .bench_coverage import checked_bench_teams
            incomplete_teams = (checked_bench_teams(
                league_state, missing, bench_checks, forecasts, evaluation_as_of,
            ) if bench_checks else postseason_bench_gap_teams(league_state, missing))
            if (not incomplete_teams or missing != set(postseason_bench_gaps)
                    or scenario_reuse is not None or reuse_simulation_result is not None
                    or affected_team_ids is not None):
                raise ValueError(f"ROS Simulation coverage missing for {len(missing)} rostered players")
        if any(f.horizon != forecast_horizon or f.metric != ForecastMetric.FANTASY_POINTS
               or f.period_start != start or f.period_end != end for f in forecasts):
            raise ValueError("ROS Simulation requires exact completed-week forward coordinates")
    if any(item.as_of > evaluation_as_of for item in forecasts):
        raise ValueError("simulation forecast evidence cannot postdate LeagueState")
    if not league_state.nfl_team_byes:
        raise ValueError("canonical NFL bye-week state is required for live simulation")
    generated = generated_at or datetime.now(UTC)
    if generated.tzinfo is None:
        raise ValueError("generated_at must be timezone-aware")
    generated = max(generated, evaluation_as_of)

    with sample_rss_phase("simulation.forecast_attachment"):
        effective_forecasts = (forecasts if forecast_horizon == ForecastHorizon.REST_OF_SEASON else
            attach_provisional_position_floor_forecasts(
                league_state, forecasts, as_of=evaluation_as_of, horizon=forecast_horizon,
            ))
    fallback_ids = {
        item.player_id
        for item in effective_forecasts
        if item.source == PROVISIONAL_POSITION_FLOOR_SOURCE
    }

    fantasy_weeks, playoff_weeks, factual_path = scoring_weeks(league_state)
    scoring_panel_weeks = tuple(sorted(set(fantasy_weeks) | set(playoff_weeks)))
    if not scoring_panel_weeks and not factual_path:
        raise ValueError(
            "canonical forward fantasy scoring weeks are required for live simulation"
        )

    ordered_teams = tuple(sorted(league_state.teams, key=lambda item: item.team_id))
    ordered_team_ids = tuple(team.team_id for team in ordered_teams)
    structure_fingerprint = simulation_structure_dependency_fingerprint(league_state)
    forecast_fingerprint = simulation_forecast_dependency_fingerprint(
        forecasts,
        forecast_model_version=forecast_model_version,
    )
    affected = set(affected_team_ids or ())
    if affected - set(ordered_team_ids):
        raise ValueError("affected_team_ids must reference canonical league teams")
    if scenario_reuse is not None:
        if affected_team_ids is None:
            raise ValueError("scenario reuse requires explicit affected_team_ids")
        if scenario_reuse.structure_fingerprint != structure_fingerprint:
            raise ValueError("scenario reuse structure fingerprint does not match alternate State")
        if scenario_reuse.forecast_fingerprint != forecast_fingerprint:
            raise ValueError("scenario reuse forecast fingerprint does not match Forecast evidence")

    reusable_lineups = scenario_reuse.lineup_map() if scenario_reuse is not None else {}
    lineups: dict[str, OptimizedTeamLineup] = {}
    incomplete_team_names: list[str] = []
    with sample_rss_phase("simulation.lineup_compilation"):
        for team in ordered_teams:
            lineup = (
                reusable_lineups.get(team.team_id)
                if scenario_reuse is not None and team.team_id not in affected
                else None
            )
            if lineup is None:
                lineup = optimize_team_lineup(
                    league_state,
                    effective_forecasts,
                    team_id=team.team_id,
                    as_of=evaluation_as_of,
                    horizon=forecast_horizon,
                    allow_unfilled_slots=True,
                )
            lineups[team.team_id] = lineup
            if lineup.unfilled_slots:
                slots = ", ".join(
                    f"{item.slot.value}{item.slot_index}" for item in lineup.unfilled_slots
                )
                incomplete_team_names.append(f"{team.display_name} ({slots})")

    # The kernel accepts a rectangular panel. Every gap is outside the remaining
    # bracket or cleared every weekly lineup. Never publish a partial lineup as
    # complete or use it as a league ranking denominator.
    position_strength_rows = () if incomplete_teams else build_league_relative_position_strengths(
        tuple(lineups[team.team_id] for team in ordered_teams)
    )
    position_strengths_by_team = {
        team.team_id: tuple(
            row for row in position_strength_rows if row.team_id == team.team_id
        )
        for team in ordered_teams
    }

    with sample_rss_phase("simulation.weekly_scoring_panel"):
        if not scoring_panel_weeks:
            forward_weekly_scoring = ()
        elif scenario_reuse is None:
            forward_weekly_scoring = build_bye_aware_weekly_team_scoring_panel(
                league_state,
                effective_forecasts,
                team_ids=ordered_team_ids,
                weeks=scoring_panel_weeks,
                as_of=evaluation_as_of,
                horizon=forecast_horizon,
                baseline_lineups=lineups,
            )
        else:
            if scenario_reuse.scoring_panel_weeks != scoring_panel_weeks:
                raise ValueError("scenario reuse scoring weeks do not match alternate State")
            reusable_rows = tuple(
                row
                for row in scenario_reuse.forward_weekly_scoring
                if row.team_id not in affected
            )
            rebuilt_rows = (
                build_bye_aware_weekly_team_scoring_panel(
                    league_state,
                    effective_forecasts,
                    team_ids=tuple(
                        team_id for team_id in ordered_team_ids if team_id in affected
                    ),
                    weeks=scoring_panel_weeks,
                    as_of=evaluation_as_of,
                    horizon=forecast_horizon,
                    baseline_lineups=lineups,
                )
                if affected
                else ()
            )
            row_by_key = {
                (row.team_id, row.week): row
                for row in (*reusable_rows, *rebuilt_rows)
            }
            required_keys = {
                (team_id, week)
                for team_id in ordered_team_ids
                for week in scoring_panel_weeks
            }
            if set(row_by_key) != required_keys:
                raise ValueError("scenario reuse weekly scoring coverage is incomplete")
            forward_weekly_scoring = tuple(
                row_by_key[(team_id, week)]
                for team_id in ordered_team_ids
                for week in scoring_panel_weeks
            )
    regular_week_set = set(fantasy_weeks)
    playoff_week_set = set(playoff_weeks)
    weekly_scoring = tuple(
        row for row in forward_weekly_scoring if row.week in regular_week_set
    )
    playoff_weekly_scoring = tuple(
        row for row in forward_weekly_scoring if row.week in playoff_week_set
    )
    team_names = {team.team_id: team.display_name for team in ordered_teams}
    bye_week_unfilled = [
        f"{team_names[row.team_id]} W{row.week}"
        for row in forward_weekly_scoring
        if "explicit_unfilled_zero" in row.model_version
        and not lineups[row.team_id].unfilled_slots
    ]

    next_draft_season = league_state.league.season + 1
    explicit_draft_order_policy = resolve_draft_order_policy(
        league_state.draft_order_policies,
        league_id=league_state.league.league_id,
        draft_season=next_draft_season,
        as_of=league_state.as_of,
    )

    with sample_rss_phase("simulation.input_and_schedule_materialization"):
        request = build_regular_season_simulation_input(
            league_state,
            weekly_scoring=weekly_scoring,
            playoff_weekly_scoring=playoff_weekly_scoring,
            # A provisional season outlook cannot supply slot probabilities to Value.
            future_pick_draft_season=None if bench_checks else next_draft_season,
            future_pick_draft_order_policy=None if bench_checks else explicit_draft_order_policy,
            simulation_count=simulation_count,
            seed=seed,
            model_version="next4-live-current-season-v13:progressive-selective-scenarios-v1:replayable-multiverse-v1:governed-standard-draft-order-fallback:team-origin-pick-slots:common-world-counterfactual-coordinate:finish-seed-bye-outputs:factual-completed-weeks:playoff-week-scoring:empirical-weekly-volatility:league-configured-postseason",
            rng_protocol=rng_protocol,
            rng_batch_size=rng_batch_size,
        )
    log_object_graph(
        "simulation.forecast_boundary",
        raw_forecasts=forecasts,
        effective_forecasts=effective_forecasts,
        lineups=lineups,
        weekly_scoring=weekly_scoring,
        playoff_weekly_scoring=playoff_weekly_scoring,
        request=request,
        all_inputs=(
            forecasts,
            effective_forecasts,
            lineups,
            weekly_scoring,
            playoff_weekly_scoring,
            request,
        ),
    )
    with sample_rss_phase("simulation.kernel_and_result_aggregation"):
        if reuse_simulation_result is not None:
            if affected:
                raise ValueError("competitive Simulation reuse requires no affected team rosters")
            if scenario_reuse is None:
                raise ValueError("competitive Simulation reuse requires proven scenario preparation")
            if (
                reuse_simulation_result.simulation_count != simulation_count
                or reuse_simulation_result.seed != seed
                or reuse_simulation_result.rng_protocol != rng_protocol
            ):
                raise ValueError("competitive Simulation reuse replay identity does not match request")
            simulation = reuse_simulation_result
        else:
            simulation = simulate_regular_season(request, cooperative_yield=cooperative_yield)
    if bench_checks:
        simulation = simulation.model_copy(update={
            "future_pick_unavailability_reason": "provisional_bench_coverage",
        })
    with sample_rss_phase("simulation.post_kernel_analytics_aggregation"):
        scoring_dispersion_diagnostic = build_scoring_dispersion_diagnostic(
            weekly_scoring or playoff_weekly_scoring,
            simulation,
            baseline_lineups=lineups,
            fallback_player_ids=fallback_ids,
        ) if forward_weekly_scoring and not incomplete_teams else None
        outcomes = {item.team_id: item for item in simulation.outcomes}
        competitive_state_policy = (
            derive_league_relative_competitive_state_policy(
                simulation.outcomes,
                as_of=league_state.as_of,
            )
            if all(item.playoff_probability is not None for item in simulation.outcomes)
            else None
        )

    warnings: list[AnalyticsWarning] = [
        AnalyticsWarning(
            kind=AnalyticsWarningKind.MISSING_EVIDENCE,
            code="value_not_enriched",
            message=(
                "Authoritative NEXT-2 forecasts and NEXT-4 competitive simulation/team consequences are attached. "
                "NEXT-3 dynasty value and downstream trade/opportunity evidence remain pending."
            ),
            source_component="product-runtime",
        ),
        AnalyticsWarning(
            kind=AnalyticsWarningKind.PROVISIONAL,
            code="weekly_mean_decomposition_provisional",
            message=(
                "Simulation is bye-aware and re-optimizes each roster whenever weekly availability changes. "
                "Identical availability states reuse the same optimized lineup. "
                + ("Participation-adjusted ROS means are distributed over remaining eligible NFL games. "
                   if forecast_horizon == ForecastHorizon.REST_OF_SEASON else
                   "Player season means are converted to equal active-NFL-game means. ")
                + "This remains a provisional weekly bridge until direct multi-source weekly NEXT-2 forecast means "
                "are promoted. Weekly scoring volatility is independently calibrated from actual historical weekly "
                "outcomes and is not derived from season forecast uncertainty."
            ),
            source_component="forecast",
        ),
    ]
    if competitive_state_policy is not None:
        warnings.append(
            AnalyticsWarning(
                kind=AnalyticsWarningKind.PROVISIONAL,
                code="competitive_state_policy_league_relative",
                message=(
                    "Calculated competitive state is classified from the current authoritative Simulation "
                    "distribution using transparent league-relative quartiles. This classification remains "
                    "provisional until historical competitive-state calibration is promoted."
                ),
                source_component="team-utility",
            )
        )
    else:
        reasons = sorted(
            {
                item.playoff_unavailability_reason or "playoff_rules_unavailable"
                for item in simulation.outcomes
            }
        )
        warnings.append(
            AnalyticsWarning(
                kind=AnalyticsWarningKind.MISSING_EVIDENCE,
                code="league_playoff_rules_unavailable",
                message=(
                    "Playoff qualification/title outputs and playoff-dependent calculated team state are unavailable "
                    "because canonical LeagueRules do not establish a supported qualification policy: "
                    + "; ".join(reasons)
                    + ". Regular-season wins and finish distributions remain available."
                ),
                source_component="state",
            )
        )
    if bench_checks:
        warnings.append(AnalyticsWarning(
            kind=AnalyticsWarningKind.PROVISIONAL,
            code="provisional_bench_coverage",
            message=("Provisional odds. Missing bench projections did not change any weekly "
                     "starters at twice the higher of season and recent scoring pace. "
                     "Only projected starters contribute points. Roster scenarios are withheld."),
            source_component="forecast",
        ))
    elif incomplete_teams:
        warnings.append(AnalyticsWarning(
            kind=AnalyticsWarningKind.MISSING_EVIDENCE,
            code="postseason_bench_coverage",
            message=("Bench projections are missing only on teams with no remaining games. "
                     "Playoff odds are available. Incomplete lineups and league-wide "
                     "lineup comparisons are withheld."),
            source_component="forecast",
        ))
    if fallback_ids:
        warnings.append(
            AnalyticsWarning(
                kind=AnalyticsWarningKind.PROVISIONAL,
                code="position_floor_forecast_fallback",
                message=(
                    f"{len(fallback_ids)} active roster player(s) lacked direct live forecast coverage and use the "
                    "governed conservative same-position floor forecast with widest observed position uncertainty."
                ),
                source_component="forecast",
            )
        )
    if incomplete_team_names:
        warnings.append(
            AnalyticsWarning(
                kind=AnalyticsWarningKind.PROVISIONAL,
                code="explicit_unfilled_lineup_slots",
                message=(
                    "Roster state cannot legally fill every starter slot for: "
                    + "; ".join(incomplete_team_names)
                    + ". Unfilled slots contribute zero points; no taxi/free-agent player is fabricated."
                ),
                source_component="team-utility",
            )
        )
    if bye_week_unfilled:
        warnings.append(
            AnalyticsWarning(
                kind=AnalyticsWarningKind.PROVISIONAL,
                code="bye_week_unfilled_lineup_slots",
                message=(
                    "Bye-week availability leaves at least one legal starter slot unfilled for: "
                    + "; ".join(bye_week_unfilled)
                    + ". Those week-specific slots contribute zero points."
                ),
                source_component="team-utility",
            )
        )

    context = AnalyticsContext(
        schema_version="1",
        league_id=league_state.league.league_id,
        league_state_id=league_state.state_id,
        as_of=league_state.as_of,
        generated_at=generated,
        forecast_evaluation_as_of=(evaluation_as_of if forecast_horizon == ForecastHorizon.REST_OF_SEASON else None),
        lineage=(
            ModelLineageEntry(component="state", model_version=league_state.schema_version),
            ModelLineageEntry(component="forecast", model_version=forecast_model_version),
            ModelLineageEntry(component="lineup", model_version="next4-lineup-v3:bye-aware"),
            ModelLineageEntry(
                component="position_strength",
                model_version="next4-league-relative-position-strength-v1",
            ),
            ModelLineageEntry(
                component="weekly_volatility",
                model_version="next2-weekly-volatility-v1:2023-2025-position-cv",
            ),
            ModelLineageEntry(
                component="team_scoring",
                model_version="next4-weekly-team-scoring-v4:bye_aware_empirical_weekly_volatility",
            ),
            ModelLineageEntry(component="simulation", model_version=simulation.model_version),
            ModelLineageEntry(
                component="scoring_dispersion_diagnostic",
                model_version=(scoring_dispersion_diagnostic.model_version if scoring_dispersion_diagnostic
                               else "unavailable:incomplete-ros" if incomplete_teams
                               else "unavailable:no-unplayed-games"),
            ),
            ModelLineageEntry(
                component="competitive_state_policy",
                model_version=(
                    competitive_state_policy.model_version
                    if competitive_state_policy is not None
                    else "unavailable:league-playoff-rules"
                ),
            ),
            ModelLineageEntry(component="team_utility", model_version="next4-live-team-utility-v5:resilience-driver-identity"),
        ),
        warnings=tuple(warnings),
    )

    with sample_rss_phase("simulation.team_utility_and_analytics_views"):
        team_views: list[TeamAnalyticsView] = []
        for team in ordered_teams:
            utility = None
            if team.team_id not in incomplete_teams:
                try:
                    utility = assemble_team_utility_vector(
                        league_state,
                        effective_forecasts,
                        team_id=team.team_id,
                        as_of=evaluation_as_of,
                        horizon=forecast_horizon,
                        competitive_outcome=outcomes[team.team_id],
                        competitive_state_policy=competitive_state_policy,
                        model_version="next4-live-team-utility-v5:resilience-driver-identity",
                    )
                except ValueError:
                    if not lineups[team.team_id].unfilled_slots:
                        raise
            if utility is None:
                utility = TeamUtilityVector(
                    team_id=team.team_id,
                    as_of=league_state.as_of,
                    competitive_outcome=outcomes[team.team_id],
                    calculated_competitive_state=(
                        classify_calculated_competitive_state(
                            outcomes[team.team_id],
                            competitive_state_policy,
                            as_of=league_state.as_of,
                        )
                        if competitive_state_policy is not None
                        else CalculatedCompetitiveState.UNKNOWN
                    ),
                    model_version="next4-live-team-utility-v5:resilience-driver-identity:resilience_unavailable_incomplete_roster",
                )
            team_views.append(
                build_team_analytics_view(
                    league_state,
                    context=context,
                    team_id=team.team_id,
                    forecasts=display_forecasts + forecasts,
                    optimized_lineup=None if team.team_id in incomplete_teams else lineups[team.team_id],
                    position_strengths=position_strengths_by_team[team.team_id],
                    utility=utility,
                )
            )

        views = tuple(team_views)
        league_view = build_league_analytics_view(
            context=context,
            team_views=views,
        )
    preparation = None if incomplete_teams else ScenarioSimulationPreparation(
        source_state_id=league_state.state_id,
        structure_fingerprint=structure_fingerprint,
        forecast_fingerprint=forecast_fingerprint,
        scoring_panel_weeks=scoring_panel_weeks,
        lineups=tuple(lineups[team_id] for team_id in ordered_team_ids),
        forward_weekly_scoring=forward_weekly_scoring,
    )
    return LiveSimulationAnalyticsResult(
        league_view=league_view,
        team_views=views,
        simulation_result=simulation,
        scoring_dispersion_diagnostic=scoring_dispersion_diagnostic,
        scenario_preparation=preparation,
        model_version=simulation_model_version_for_rng_protocol(rng_protocol),
    )
