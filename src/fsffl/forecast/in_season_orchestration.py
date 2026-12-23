from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Iterable

from fsffl.providers.sleeper_weekly_stats import SleeperWeeklyStatLine, SleeperWeeklyStatsSource
from fsffl.state.models import LeagueState, Position, Provenance

from .backtest import RealizedOutcome
from .fumbles_lost_first_party import build_first_party_fumbles_lost_supplement
from .in_season_runtime import InSeasonForecastRuntimeResult, ProjectionHistoryWriter, build_in_season_forecasts
from .league_scoring import derive_league_scoring_result
from .models import ForecastDistribution, ForecastHorizon, ForecastMetric, ForecastObservation
from .season_rollforward import (
    compose_completed_actuals_only,
    compose_completed_actuals_with_ros,
    compose_completed_actuals_with_ros_per_player,
)


NFL_REGULAR_SEASON_WEEKS = 18
NFL_GAMES_PER_TEAM = 17
FALLBACK_MODEL_VERSION = "next2-preseason-remaining-prior-v1"
FUMBLES_ROS_MODEL_VERSION = "next2-fumbles-lost-rest-of-season-schedule-v1"


def canonical_week_window(season: int, week: int) -> tuple[datetime, datetime]:
    """Structural week identity used consistently for actual/ROS overlap guards."""

    if not 1 <= week <= NFL_REGULAR_SEASON_WEEKS:
        raise ValueError("NFL week must be between 1 and 18")
    start = datetime(season, 9, 1, tzinfo=UTC) + timedelta(weeks=week - 1)
    return start, start + timedelta(weeks=1)


def _score_raw_stats(league_state: LeagueState, stats: dict[str, float] | object) -> float:
    if not isinstance(stats, dict):
        stats = dict(stats)
    return sum(float(stats.get(rule.stat, 0.0)) * rule.points for rule in league_state.league.rules.scoring)


def realized_fantasy_points_from_weekly_stats(
    league_state: LeagueState,
    *,
    lines: Iterable[SleeperWeeklyStatLine],
    week: int,
    finalized_at: datetime,
) -> tuple[RealizedOutcome, ...]:
    """Convert measured raw stats to league fantasy points inside Forecast authority."""

    if finalized_at.tzinfo is None:
        raise ValueError("actual finalization time must be timezone-aware")
    start, end = canonical_week_window(league_state.league.season, week)
    players = {player.player_id: player for player in league_state.players}
    output: list[RealizedOutcome] = []
    for line in lines:
        if line.season != league_state.league.season or line.week != week:
            raise ValueError("weekly actual stat identity does not match requested league season/week")
        player = players.get(line.player_id)
        if player is None or player.position not in {Position.QB, Position.RB, Position.WR, Position.TE}:
            continue
        output.append(
            RealizedOutcome(
                player_id=line.player_id,
                position=player.position,
                metric=ForecastMetric.FANTASY_POINTS,
                period_start=start,
                period_end=end,
                actual=_score_raw_stats(league_state, line.stats),
                finalized_at=max(finalized_at.astimezone(UTC), end),
                provenance=Provenance(
                    source="sleeper:weekly_nfl_stats",
                    retrieved_at=line.captured_at,
                    effective_at=end,
                    source_version=SleeperWeeklyStatsSource.source_version,
                ),
            )
        )
    return tuple(sorted(output, key=lambda item: item.player_id))


def load_completed_actuals(
    league_state: LeagueState,
    *,
    source: SleeperWeeklyStatsSource,
    completed_through_week: int,
) -> tuple[RealizedOutcome, ...]:
    if not 0 <= completed_through_week <= NFL_REGULAR_SEASON_WEEKS:
        raise ValueError("completed_through_week is outside NFL regular season")
    actuals: list[RealizedOutcome] = []
    for week in range(1, completed_through_week + 1):
        lines = source.fetch_week(season=league_state.league.season, week=week)
        _, end = canonical_week_window(league_state.league.season, week)
        captured = max((line.captured_at for line in lines), default=end)
        actuals.extend(
            realized_fantasy_points_from_weekly_stats(
                league_state,
                lines=lines,
                week=week,
                finalized_at=max(captured, end),
            )
        )
    return tuple(actuals)


def _remaining_games_for_player(
    league_state: LeagueState,
    *,
    player_id: str,
    completed_through_week: int,
) -> int:
    player = next((item for item in league_state.players if item.player_id == player_id), None)
    if player is None:
        return 0
    remaining_weeks = set(range(completed_through_week + 1, NFL_REGULAR_SEASON_WEEKS + 1))
    nfl_team = (player.nfl_team or "").upper().strip()
    if nfl_team:
        bye = next(
            (
                item.week
                for item in league_state.nfl_team_byes
                if item.season == league_state.league.season and item.nfl_team == nfl_team
            ),
            None,
        )
        if bye in remaining_weeks:
            remaining_weeks.remove(bye)
    else:
        # Without team/bye evidence, use the structural 17-of-18 expectation.
        return round(len(remaining_weeks) * NFL_GAMES_PER_TEAM / NFL_REGULAR_SEASON_WEEKS)
    return len(remaining_weeks)


def remaining_prior_from_preseason(
    league_state: LeagueState,
    *,
    preseason_season_forecasts: tuple[ForecastObservation, ...],
    completed_through_week: int,
    as_of: datetime,
) -> tuple[ForecastObservation, ...]:
    """Project only the unplayed share of the immutable preseason prior.

    This never subtracts observed production from a preseason total. It converts the
    preseason per-active-game expectation to the remaining schedule, so completed
    actuals can be added exactly once by the season roll-forward.
    """

    if as_of.tzinfo is None:
        raise ValueError("remaining prior as_of must be timezone-aware")
    next_week = min(completed_through_week + 1, NFL_REGULAR_SEASON_WEEKS)
    period_start, _ = canonical_week_window(league_state.league.season, next_week)
    _, period_end = canonical_week_window(league_state.league.season, NFL_REGULAR_SEASON_WEEKS)
    output: list[ForecastObservation] = []
    for forecast in preseason_season_forecasts:
        if forecast.horizon != ForecastHorizon.SEASON or forecast.metric != ForecastMetric.FANTASY_POINTS:
            continue
        games = _remaining_games_for_player(
            league_state,
            player_id=forecast.player_id,
            completed_through_week=completed_through_week,
        )
        factor = max(0.0, min(1.0, games / NFL_GAMES_PER_TEAM))
        dist = forecast.distribution
        output.append(
            ForecastObservation(
                player_id=forecast.player_id,
                position=forecast.position,
                horizon=ForecastHorizon.REST_OF_SEASON,
                metric=ForecastMetric.FANTASY_POINTS,
                period_start=period_start,
                period_end=period_end,
                distribution=ForecastDistribution(
                    mean=dist.mean * factor,
                    stddev=dist.stddev * factor,
                    p10=dist.p10 * factor if dist.p10 is not None else None,
                    p50=dist.p50 * factor if dist.p50 is not None else None,
                    p90=dist.p90 * factor if dist.p90 is not None else None,
                ),
                source="fsffl:preseason_remaining_prior",
                model_version=FALLBACK_MODEL_VERSION,
                as_of=as_of.astimezone(UTC),
                provenance=Provenance(
                    source=f"fsffl:preseason_remaining_prior[{forecast.source}]",
                    retrieved_at=min(forecast.provenance.retrieved_at, as_of),
                    effective_at=min(forecast.provenance.effective_at, as_of),
                    provider_ref=forecast.provenance.provider_ref,
                    source_version=FALLBACK_MODEL_VERSION,
                ),
            )
        )
    if not output:
        raise ValueError("no valid preseason season fantasy-point evidence is available for fallback")
    return tuple(sorted(output, key=lambda item: item.player_id))


def build_current_ros_fumbles_lost_supplement_observations(
    league_state: LeagueState,
    *,
    current_runtime: InSeasonForecastRuntimeResult,
    stats_source: SleeperWeeklyStatsSource,
    completed_through_week: int,
    as_of: datetime,
    eligible_player_ids: set[str] | frozenset[str] | None = None,
) -> tuple[ForecastObservation, ...]:
    """Build schedule-scaled first-party FUMBLES_LOST rows for eligible ROS gaps.

    By default eligibility is limited to strict scorer partials whose only missing
    active coordinate is fum_lost. Dynamic roster callers may supply exact-State
    roster IDs after proving a single provider has every other required stat.
    This returns the separately sourced model coordinate; it never adds provider
    weight or supplies any other missing statistic.
    """
    if as_of.tzinfo is None:
        raise ValueError("current ROS FUMBLES_LOST fallback as_of must be timezone-aware")
    eligible: dict[tuple[str, Position], tuple[datetime, datetime, datetime]] = {}
    if eligible_player_ids is None:
        for item in current_runtime.partial_fantasy_point_forecasts:
            if (
                tuple(sorted(item.omitted_rule_stats)) == ("fum_lost",)
                and item.horizon == ForecastHorizon.REST_OF_SEASON
            ):
                eligible[(item.player_id, item.position)] = (
                    item.period_start, item.period_end, item.as_of
                )
    else:
        players = {item.player_id: item for item in league_state.players}
        period_start, _ = canonical_week_window(
            league_state.league.season, completed_through_week + 1
        )
        _, period_end = canonical_week_window(
            league_state.league.season, NFL_REGULAR_SEASON_WEEKS
        )
        source_rows = tuple(
            item
            for item in current_runtime.source_observations
            if item.horizon == ForecastHorizon.REST_OF_SEASON
            and item.player_id in eligible_player_ids
        )
        as_of_by_player = {
            player_id: max(item.as_of for item in source_rows if item.player_id == player_id)
            for player_id in eligible_player_ids
            if any(item.player_id == player_id for item in source_rows)
        }
        for player_id, observed_as_of in as_of_by_player.items():
            player = players.get(player_id)
            if player is not None and player.position in {
                Position.QB, Position.RB, Position.WR, Position.TE
            }:
                eligible[(player_id, player.position)] = (
                    period_start, period_end, observed_as_of
                )
    if not eligible:
        return ()

    supplement = build_first_party_fumbles_lost_supplement(
        league_state,
        base_observations=(),
        stats_source=stats_source,
        clock=lambda: as_of,
    )
    ros_supplement: list[ForecastObservation] = []
    for observation in supplement.observations:
        window = eligible.get((observation.player_id, observation.position))
        if window is None:
            continue
        period_start, period_end, provider_as_of = window
        remaining_games = _remaining_games_for_player(
            league_state,
            player_id=observation.player_id,
            completed_through_week=completed_through_week,
        )
        factor = max(0.0, min(1.0, remaining_games / NFL_GAMES_PER_TEAM))
        version = f"{observation.model_version}:{FUMBLES_ROS_MODEL_VERSION}"
        ros_supplement.append(
            observation.model_copy(
                update={
                    "horizon": ForecastHorizon.REST_OF_SEASON,
                    "period_start": period_start,
                    "period_end": period_end,
                    "distribution": ForecastDistribution(
                        mean=observation.distribution.mean * factor,
                        stddev=observation.distribution.stddev * factor,
                    ),
                    "as_of": max(
                        provider_as_of, observation.as_of, supplement.authority_valid_from
                    ),
                    "model_version": version,
                    "provenance": observation.provenance.model_copy(
                        update={
                            "source_version": (
                                f"{observation.provenance.source_version};"
                                f"ros_schedule={FUMBLES_ROS_MODEL_VERSION};"
                                f"remaining_games={remaining_games}"
                            )
                        }
                    ),
                }
            )
        )
    return tuple(sorted(
        ros_supplement,
        key=lambda item: (item.player_id, item.position.value, item.metric.value),
    ))


def fill_current_ros_fumbles_lost_gaps(
    league_state: LeagueState,
    *,
    current_runtime: InSeasonForecastRuntimeResult,
    stats_source: SleeperWeeklyStatsSource,
    completed_through_week: int,
    as_of: datetime,
) -> tuple[tuple[ForecastObservation, ...], int]:
    """Use accepted first-party FUMBLES_LOST authority for current ROS scoring gaps.

    Ordinary provider evidence still requires two independent sources. Only the
    missing fum_lost coordinate may be supplied by this separate Forecast model.
    """
    eligible_player_ids = {
        item.player_id
        for item in current_runtime.partial_fantasy_point_forecasts
        if tuple(sorted(item.omitted_rule_stats)) == ("fum_lost",)
        and item.horizon == ForecastHorizon.REST_OF_SEASON
    }
    if not eligible_player_ids:
        return current_runtime.fantasy_point_forecasts, 0
    try:
        ros_supplement = build_current_ros_fumbles_lost_supplement_observations(
            league_state,
            current_runtime=current_runtime,
            stats_source=stats_source,
            completed_through_week=completed_through_week,
            as_of=as_of,
        )
    except Exception:
        # Preserve the strict partial so the existing governed preseason fallback
        # can run; model input failure does not abort other player rows.
        return current_runtime.fantasy_point_forecasts, 0
    if not ros_supplement:
        return current_runtime.fantasy_point_forecasts, 0
    rescored = derive_league_scoring_result(
        current_runtime.raw_ensemble,
        rules=league_state.league.rules,
        supplemental_observations=ros_supplement,
        source="fsffl:in-season-league-scored",
        model_version="next2-in-season-runtime-v1",
    )
    current_keys = {
        (item.player_id, item.position, item.metric)
        for item in current_runtime.fantasy_point_forecasts
    }
    additions = tuple(
        item for item in rescored.authoritative_forecasts
        if item.player_id in eligible_player_ids
        and (item.player_id, item.position, item.metric) not in current_keys
    )
    return (
        tuple(sorted(
            current_runtime.fantasy_point_forecasts + additions,
            key=lambda item: (
                item.player_id, item.position.value, item.metric.value, item.source
            ),
        )),
        len(additions),
    )


def fill_current_ros_coverage_gaps(
    league_state: LeagueState,
    *,
    current_ros_forecasts: tuple[ForecastObservation, ...],
    preseason_season_forecasts: tuple[ForecastObservation, ...],
    scoring_gap_positions: dict[str, Position],
    completed_through_week: int,
    as_of: datetime,
) -> tuple[tuple[ForecastObservation, ...], int]:
    """Fill only strict-scorer player gaps from the accepted remaining preseason prior.

    Current ROS remains authoritative for every player it supports. The immutable
    preseason fallback is used only when strict current scoring retained a partial
    player row with omitted active scoring coordinates. Any eligible fallback row is
    rebound to that strict current row's canonical position before season composition,
    so completed actuals and ROS share the same player/position key. A player absent
    from current raw/scored evidence entirely is not backfilled. Missing evidence is never
    converted to zero and a player remains absent if the governed prior cannot
    support him.
    """

    if not preseason_season_forecasts or not scoring_gap_positions:
        return current_ros_forecasts, 0

    fallback = remaining_prior_from_preseason(
        league_state,
        preseason_season_forecasts=preseason_season_forecasts,
        completed_through_week=completed_through_week,
        as_of=as_of,
    )
    current_keys = {
        (item.player_id, item.position, item.metric)
        for item in current_ros_forecasts
        if item.horizon == ForecastHorizon.REST_OF_SEASON
        and item.metric == ForecastMetric.FANTASY_POINTS
    }
    additions_list: list[ForecastObservation] = []
    for item in fallback:
        current_position = scoring_gap_positions.get(item.player_id)
        if current_position is None:
            continue
        candidate = (
            item
            if item.position == current_position
            else item.model_copy(update={"position": current_position})
        )
        if (candidate.player_id, candidate.position, candidate.metric) in current_keys:
            continue
        additions_list.append(candidate)
    additions = tuple(additions_list)
    return (
        tuple(
            sorted(
                current_ros_forecasts + additions,
                key=lambda item: (
                    item.player_id,
                    item.position.value,
                    item.metric.value,
                    item.source,
                ),
            )
        ),
        len(additions),
    )


class GovernedInSeasonResult:
    def __init__(
        self,
        *,
        completed_through_week: int,
        season_outlook: tuple[ForecastObservation, ...],
        forward_forecasts: tuple[ForecastObservation, ...],
        evidence_basis: str,
        current_runtime: InSeasonForecastRuntimeResult | None,
        current_failure: str | None,
        season_outlook_failures: dict[str, str] | None = None,
        completed_actuals: tuple[RealizedOutcome, ...] = (),
    ) -> None:
        self.completed_through_week = completed_through_week
        self.season_outlook = season_outlook
        self.forward_forecasts = forward_forecasts
        self.evidence_basis = evidence_basis
        self.current_runtime = current_runtime
        self.current_failure = current_failure
        self.season_outlook_failures = dict(season_outlook_failures or {})
        self.completed_actuals = completed_actuals
        self.omission_paces = ()


def build_governed_in_season_outlook(
    league_state: LeagueState,
    *,
    preseason_season_forecasts: tuple[ForecastObservation, ...],
    stats_source: SleeperWeeklyStatsSource | None = None,
    history_writer: ProjectionHistoryWriter | None = None,
    clock: callable | None = None,
    allow_governed_fumbles_ros_gap: bool = False,
    runtime_builder=None,
) -> GovernedInSeasonResult:
    """Compose finalized actual weeks with current ROS, or a legitimate prior fallback."""

    source = stats_source or SleeperWeeklyStatsSource()
    nfl_state = source.fetch_nfl_state()
    if nfl_state.season != league_state.league.season:
        raise ValueError("Sleeper NFL state season does not match league season")
    completed = nfl_state.completed_through_week
    actuals = load_completed_actuals(
        league_state,
        source=source,
        completed_through_week=completed,
    )
    if completed == NFL_REGULAR_SEASON_WEEKS:
        season_start = canonical_week_window(league_state.league.season, 1)[0]
        season_end = canonical_week_window(
            league_state.league.season, NFL_REGULAR_SEASON_WEEKS
        )[1]
        return GovernedInSeasonResult(
            completed_through_week=completed,
            season_outlook=compose_completed_actuals_only(
                completed_actuals=actuals,
                season_start=season_start,
                season_end=season_end,
            ),
            forward_forecasts=(),
            evidence_basis="completed_actuals_only",
            current_runtime=None,
            current_failure=None,
            completed_actuals=actuals,
        )

    next_week = completed + 1
    period_start, _ = canonical_week_window(league_state.league.season, next_week)
    _, period_end = canonical_week_window(league_state.league.season, NFL_REGULAR_SEASON_WEEKS)
    now = (clock or (lambda: datetime.now(UTC)))()
    if now.tzinfo is None:
        raise ValueError("in-season orchestration clock must be timezone-aware")

    current_runtime: InSeasonForecastRuntimeResult | None = None
    current_failure: str | None = None
    try:
        current_runtime = (runtime_builder or build_in_season_forecasts)(
            league_state,
            horizon=ForecastHorizon.REST_OF_SEASON,
            period_start=period_start,
            period_end=period_end,
            history_writer=history_writer,
            clock=lambda: now,
        )
        if allow_governed_fumbles_ros_gap:
            current_ros, fumbles_player_count = fill_current_ros_fumbles_lost_gaps(
                league_state,
                current_runtime=current_runtime,
                stats_source=source,
                completed_through_week=completed,
                as_of=now,
            )
        else:
            current_ros = current_runtime.fantasy_point_forecasts
            fumbles_player_count = 0
        forward, fallback_player_count = fill_current_ros_coverage_gaps(
            league_state,
            current_ros_forecasts=current_ros,
            preseason_season_forecasts=preseason_season_forecasts,
            scoring_gap_positions={
                item.player_id: item.position
                for item in current_runtime.partial_fantasy_point_forecasts
                if item.omitted_rule_stats
            },
            completed_through_week=completed,
            as_of=now,
        )
        if fumbles_player_count and fallback_player_count:
            basis = "current_rest_of_season_with_governed_fumbles_and_preseason_gap_fallback"
        elif fumbles_player_count:
            basis = "current_rest_of_season_with_governed_fumbles_supplement"
        elif fallback_player_count:
            basis = "current_rest_of_season_with_preseason_gap_fallback"
        else:
            basis = "current_rest_of_season"
    except Exception as exc:
        current_failure = f"{type(exc).__name__}: {exc}"
        forward = remaining_prior_from_preseason(
            league_state,
            preseason_season_forecasts=preseason_season_forecasts,
            completed_through_week=completed,
            as_of=now,
        )
        basis = "preseason_remaining_prior"

    player_by_id = {player.player_id: player for player in league_state.players}
    roster_positions = {
        entry.player_id: player_by_id[entry.player_id].position
        for team_state in league_state.team_states
        for entry in team_state.roster
        if entry.player_id in player_by_id
        and player_by_id[entry.player_id].position
        in {Position.QB, Position.RB, Position.WR, Position.TE}
    }
    season_outlook, season_outlook_failures = compose_completed_actuals_with_ros_per_player(
        completed_actuals=actuals,
        ros_forecasts=forward,
        season_start=canonical_week_window(league_state.league.season, 1)[0],
        expected_roster_positions=roster_positions,
    )
    return GovernedInSeasonResult(
        completed_through_week=completed,
        season_outlook=season_outlook,
        forward_forecasts=forward,
        evidence_basis=basis,
        current_runtime=current_runtime,
        current_failure=current_failure,
        season_outlook_failures=season_outlook_failures,
        completed_actuals=actuals,
    )
