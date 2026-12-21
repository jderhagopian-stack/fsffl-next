"""Offline bridge from admitted historical trade facts to canonical weekly scoring.

First slice: isolated bilateral trades with no cuts or reserve-status changes.
Not a new model, source importer, or production grading authority. The private
caller must supply original archive receipts, a verified completion timestamp
and proof that the trade was effective before the first modeled lineup lock.
"""
from __future__ import annotations

from datetime import datetime
from typing import Mapping

from fsffl.forecast.fallback import attach_provisional_position_floor_forecasts
from fsffl.forecast.models import ForecastHorizon, ForecastObservation
from fsffl.state.historical_coverage import HistoricalEvidenceKind, HistoricalEvidenceReceipt, HistoricalSeasonIdentity
from fsffl.state.historical_trade import HistoricalTradeRecord
from fsffl.state.historical_trade_transition import TransitionStatus, verify_historical_trade_transition
from fsffl.state.models import LeagueState, RosterSlot
from fsffl.team_utility.scoring import build_bye_aware_weekly_team_scoring_panel
from fsffl.team_utility.simulation import (
    WeeklyTeamScoringDistribution, build_regular_season_simulation_input,
    resolved_playoff_rules_from_league_state, simulate_regular_season,
)
from fsffl.trade_decision.models import BilateralTradeProposal, TradeLeg
from fsffl.trade_decision.scenario import apply_bilateral_trade


def _reserve_memberships(state: LeagueState):
    return {(team.team_id, row.player_id, row.slot) for team in state.team_states
            for row in team.roster if row.slot in (RosterSlot.IR, RosterSlot.TAXI)}


def build_frozen_trade_scoring(
    *, season: HistoricalSeasonIdentity, trade: HistoricalTradeRecord,
    before: LeagueState, witness: LeagueState,
    before_receipt: HistoricalEvidenceReceipt, after_receipt: HistoricalEvidenceReceipt,
    transaction_receipt: HistoricalEvidenceReceipt,
    forecast_receipt: HistoricalEvidenceReceipt, forecast_state_id: str,
    forecasts: tuple[ForecastObservation, ...], effective_week: int,
    first_lineup_lock: datetime, horizon: ForecastHorizon,
    archived_baseline: Mapping[tuple[int, str], tuple[float, float]],
) -> tuple[tuple[WeeklyTeamScoringDistribution, ...], tuple[WeeklyTeamScoringDistribution, ...]]:
    """Only admitted source-backed, no-cut trades; exact baseline parity required.

    first_lineup_lock is a caller-certified historical league/football clock,
    not an inferred kickoff. The witness verifies ownership only; its football
    facts, scores, forecasts and discretionary lineup changes are never inputs.
    """
    if first_lineup_lock.tzinfo is None or first_lineup_lock.utcoffset() is None:
        raise ValueError("lineup lock must be timezone-aware")
    if transaction_receipt.season != season or transaction_receipt.kind != HistoricalEvidenceKind.TRANSACTIONS or transaction_receipt.effective_at != trade.completed_at or transaction_receipt.available_at is None or transaction_receipt.evidence_id != trade.transaction_id:
        raise ValueError("exact completed transaction receipt required")
    if not trade.completed_at < first_lineup_lock:
        raise ValueError("trade must complete before first modeled lineup lock")
    if before.completed_through_week is None or effective_week != before.completed_through_week + 1:
        raise ValueError("effective week must immediately follow completed factual weeks")
    if before_receipt.available_at is None or before_receipt.available_at >= trade.completed_at:
        raise ValueError("pretrade roster receipt unavailable before completion")
    proof = verify_historical_trade_transition(
        season=season, trade=trade, before=before, after=witness,
        before_receipt=before_receipt, after_receipt=after_receipt,
    )
    if proof.status != TransitionStatus.VERIFIED:
        raise ValueError("isolated no-cut ownership transition not verified")
    if forecast_state_id != before.state_id or forecast_receipt.season != season or forecast_receipt.kind != HistoricalEvidenceKind.FORECAST or forecast_receipt.effective_at != before.as_of:
        raise ValueError("Forecast not attached to exact historical State")
    cutoff = forecast_receipt.available_at
    if cutoff is None or not before.as_of <= cutoff < trade.completed_at:
        raise ValueError("Forecast unavailable before trade completion")
    if not forecasts:
        raise ValueError("frozen Forecast is empty")
    def check_provenance(prov):
        if prov.effective_at > cutoff or prov.retrieved_at > cutoff:
            raise ValueError("post-cutoff source provenance")
    for observation in forecasts:
        if observation.as_of > cutoff:
            raise ValueError("post-cutoff Forecast observation")
        check_provenance(observation.provenance)
    for fact in (*before.player_states, *before.nfl_team_byes, *before.player_week_availability, *before.matchups):
        check_provenance(fact.provenance)
    for fact in before.player_states:
        if fact.as_of > cutoff:
            raise ValueError("post-cutoff player State")
    if len(trade.legs) != 2:
        raise ValueError("only bilateral trades supported")
    a, b = trade.legs
    proposal = BilateralTradeProposal(
        proposal_id=trade.transaction_id, as_of=before.as_of,
        side_a=TradeLeg(team_id=a.team_id, sends=a.sends),
        side_b=TradeLeg(team_id=b.team_id, sends=b.sends),
    )
    alternate = apply_bilateral_trade(before, proposal).after
    if _reserve_memberships(alternate) != _reserve_memberships(witness):
        raise ValueError("reserve-slot transition requires a separate admitted scenario")
    for world in (before, alternate):
        rules = world.league.rules
        for team in world.team_states:
            active = sum(r.slot not in (RosterSlot.IR, RosterSlot.TAXI) for r in team.roster)
            if active > rules.roster_size or sum(r.slot == RosterSlot.IR for r in team.roster) > rules.ir_size or sum(r.slot == RosterSlot.TAXI for r in team.roster) > rules.taxi_size:
                raise ValueError("roster limit requires a separately verified cut or placement")
    playoff = resolved_playoff_rules_from_league_state(before)
    regular_end = before.league.rules.fantasy_regular_season_end_week
    if regular_end is None and playoff is not None:
        regular_end = playoff.playoff_start_week - 1
    if regular_end is None or playoff is None or not effective_week <= regular_end:
        raise ValueError("regular-season and playoff coordinates required")
    weeks = (*range(effective_week, regular_end + 1), *playoff.round_weeks)
    teams = tuple(sorted(t.team_id for t in before.teams))
    # Derive position floors once on the frozen player pool. A new active
    # reserve player requires a separate admitted scenario, not a new forecast.
    frozen = attach_provisional_position_floor_forecasts(before, forecasts, as_of=cutoff, horizon=horizon)
    panels = tuple(build_bye_aware_weekly_team_scoring_panel(
        world, frozen, team_ids=teams, weeks=weeks, as_of=cutoff, horizon=horizon,
    ) for world in (before, alternate))
    expected = {(week, team) for week in weeks for team in teams}
    if set(archived_baseline) != expected:
        raise ValueError("archived baseline scoring coverage mismatch")
    from math import isclose
    for row in panels[0]:
        mean, stddev = archived_baseline[(row.week, row.team_id)]
        if not (isclose(mean, row.mean_points, rel_tol=0, abs_tol=1e-8) and
                isclose(stddev, row.stddev_points, rel_tol=0, abs_tol=1e-8)):
            raise ValueError("archived baseline scoring parity failed")
    old = {(r.week, r.team_id): (r.mean_points, r.stddev_points) for r in panels[0]}
    for row in panels[1]:
        if row.team_id not in (a.team_id, b.team_id) and old[(row.week, row.team_id)] != (row.mean_points, row.stddev_points):
            raise ValueError("nonparticipant scoring changed")
    return panels


def simulate_frozen_trade_worlds(
    before: LeagueState, panels: tuple[tuple[WeeklyTeamScoringDistribution, ...], tuple[WeeklyTeamScoringDistribution, ...]],
    *, trials: int = 50_000, seed: int = 20260905,
):
    """Run canonical Simulation on both panels with the same immutable facts."""
    playoff = resolved_playoff_rules_from_league_state(before)
    if playoff is None:
        raise ValueError("playoff rules unavailable")
    results = []
    for panel in panels:
        request = build_regular_season_simulation_input(
            before,
            weekly_scoring=tuple(row for row in panel if row.week < playoff.playoff_start_week),
            playoff_weekly_scoring=tuple(row for row in panel if row.week in playoff.round_weeks),
            simulation_count=trials, seed=seed, rng_protocol="numpy-pcg64-batched-gauss-v1",
            rng_batch_size=500, model_version="research-historical-frozen-trade-canonical-v1",
        )
        results.append(simulate_regular_season(request))
    return tuple(results)
