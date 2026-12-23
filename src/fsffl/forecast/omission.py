"""Observed scoring evidence for a missing ROS row. Never a player forecast."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from math import isfinite
from typing import Literal

from pydantic import AwareDatetime, Field

from fsffl.state.models import FrozenModel, Position
from .models import ForecastHorizon, ForecastMetric

# First post-approval boundary. Never infer omission evidence in an old edition.
EFFECTIVE = datetime(2026, 12, 23, 23, 12, 20, tzinfo=UTC)
_RECEIVING = {ForecastMetric.RECEPTIONS, ForecastMetric.REC_YARDS, ForecastMetric.REC_TD}
_CORE = {Position.TE: _RECEIVING, Position.WR: _RECEIVING,
         Position.RB: {ForecastMetric.RUSH_YARDS, ForecastMetric.RUSH_TD}}


class OmissionPace(FrozenModel):
    version: Literal["observed-pace-v1"] = "observed-pace-v1"
    state_id: str
    player_id: str
    position: Position
    completed_week: int = Field(ge=4, le=17)
    as_of: AwareDatetime
    providers: tuple[str, ...] = Field(min_length=2)
    observed_weeks: int = Field(ge=4, le=17)
    season_pace: float = Field(gt=0, allow_inf_nan=False)
    recent_pace: float = Field(allow_inf_nan=False)


def _covered_positions(runtime, positions, *, start, end, as_of):
    """Require broad, overlapping independent depth at the missing position.

    Count complete players within one revision. Razzball's cross-page timestamp
    alone cannot establish position freshness, so also require a dated peer.
    """
    independent = set(runtime.successful_source_ids) & set(runtime.coverage.independent_source_ids)
    if len(independent) < 2:
        return {}
    revisions = defaultdict(lambda: defaultdict(set))
    for row in runtime.source_observations:
        p = row.provenance
        if (row.position in positions and row.source in independent
                and row.metric in _CORE[row.position]
                and row.horizon == ForecastHorizon.REST_OF_SEASON
                and (row.period_start, row.period_end) == (start, end)
                and row.as_of <= as_of
                and as_of - timedelta(days=7) < p.effective_at <= p.retrieved_at <= as_of):
            revisions[row.position, row.source, p.effective_at, p.retrieved_at,
                      row.model_version][row.player_id].add(row.metric)
    depth = defaultdict(dict)
    for (position, source, *_), players in revisions.items():
        complete = {pid for pid, metrics in players.items() if _CORE[position] <= metrics}
        if len(complete) >= 32:
            depth[position][source] = complete
    return {position: tuple(sorted(feeds)) for position, feeds in depth.items()
            if len(feeds) >= 2 and len(set.intersection(*feeds.values())) >= 32}


def omission_paces(state, result, *, stats, as_of) -> tuple[OmissionPace, ...]:
    """After participation rules, retain facts for genuine two-feed omissions only."""
    from .in_season_orchestration import canonical_week_window

    runtime = result.current_runtime
    week = result.completed_through_week
    if (as_of < max(EFFECTIVE, state.as_of) or week != state.completed_through_week
            or not 4 <= week < 18 or result.evidence_basis != "current_rest_of_season"
            or not getattr(runtime, "ensemble_ready", False) or runtime.failed_sources
            or runtime.evaluation_as_of > as_of or stats.state is not state or not stats.valid
            or stats.weeks != set(range(1, week + 1)) or stats.captured_at is None
            or stats.captured_at > as_of):
        return ()
    # Scope retained evidence to rostered omissions. A fantasy slot never
    # changes a player's actual scoring record or any Forecast observation.
    omitted = {entry.player_id for team in state.team_states for entry in team.roster}
    omitted.difference_update(r.player_id for r in result.forward_forecasts)
    if not omitted:
        return ()
    omitted.difference_update(r.player_id for r in runtime.source_observations)
    omitted.difference_update(r.player_id for r in runtime.partial_fantasy_point_forecasts)
    candidates = {p.player_id: p.position for p in state.players
                  if p.position in _CORE and p.player_id in omitted and p.player_id in stats.totals}
    if not candidates:
        return ()
    season = state.league.season
    covered = _covered_positions(
        runtime, set(candidates.values()), start=canonical_week_window(season, week + 1)[0],
        end=canonical_week_window(season, 18)[1], as_of=as_of)
    periods = {canonical_week_window(season, w) for w in range(1, week + 1)}
    scores = defaultdict(dict)
    invalid = set()
    for row in result.completed_actuals:
        pid = row.player_id
        if candidates.get(pid) not in covered:
            continue
        if (row.position != candidates[pid] or row.metric != ForecastMetric.FANTASY_POINTS
                or (row.period_start, row.period_end) not in periods
                or row.period_start in scores[pid] or not isfinite(row.actual)
                or max(row.finalized_at, row.provenance.effective_at, row.provenance.retrieved_at) > as_of):
            invalid.add(pid)
            continue
        scores[pid][row.period_start] = row.actual
    if not scores:
        return ()
    output = []
    state_id = state.state_id
    for pid, weekly in sorted(scores.items()):
        points = [weekly[w] for w in sorted(weekly)]
        if pid in invalid or len(points) < 4 or sum(points) <= 0:
            continue
        output.append(OmissionPace(
            state_id=state_id, player_id=pid, position=candidates[pid], completed_week=week,
            as_of=as_of, providers=covered[candidates[pid]], observed_weeks=len(points),
            season_pace=sum(points) / len(points), recent_pace=sum(points[-4:]) / 4,
        ))
    return tuple(output)
