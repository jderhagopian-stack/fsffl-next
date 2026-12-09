from __future__ import annotations

from fsffl.trade_decision.scenario import apply_bilateral_trade_with_ir_placements as apply_bilateral_trade

import logging
from time import monotonic
from typing import Any, Callable

from fsffl.forecast.models import ForecastHorizon
from fsffl.team_utility import (
    compare_counterfactual_simulation_results,
    compare_team_utility_vectors,
    optimize_team_lineup,
)
from fsffl.trade_decision import (
    assess_bilateral_materiality,
    assess_negotiation_feasibility,
    assess_package_economics,
    attach_owner_strategy,
    calculate_bilateral_economic_net,
    classify_bilateral_trade_decision,
    decide_trade_disposition,
    evaluate_bilateral_trade_deltas,
    live_bounded_materiality_policy,
    live_bounded_package_premium_prior,
    resolve_mandatory_roster_cuts,
    summarize_bilateral_trade_economics,
    summarize_package_concentration,
)
from fsffl.trade_decision.models import BilateralTradeProposal
from fsffl.trade_decision.roster_economics import adjust_bilateral_market_net_for_mandatory_cuts

from .behavioral_fit_runtime import build_trade_behavioral_fit
from .behavioral_runtime import cached_behavior_profile_for_team
from .runtime import LiveForecastEvidence
from .scenario_cache import (
    ScenarioComputationStage,
    competitive_snapshots,
    run_progressive_scenario_simulation,
)
from .simulation_runtime import LiveSimulationAnalyticsResult
from .trade_decision_dimensions import build_trade_decision_dimensions
from .trade_value_adapter import cardinal_market_profiles


SimulationLoader = Callable[[Any, LiveForecastEvidence], LiveSimulationAnalyticsResult]
_PRODUCT_MODEL_VERSION = "next8-post-trade-simulation-v9:decision-completeness-fail-closed"
_logger = logging.getLogger("uvicorn.error")


def _utility_for_team(result: LiveSimulationAnalyticsResult, team_id: str):
    view = next((item for item in result.team_views if item.team_id == team_id), None)
    if view is None or view.utility is None:
        raise ValueError(f"simulation utility is unavailable for {team_id}")
    return view.utility


def _projected_starter_map(league_state, forecasts, team_ids: tuple[str, ...], *,
                           horizon=ForecastHorizon.SEASON, forecast_as_of=None):
    protected: dict[str, frozenset[str]] = {}
    for team_id in team_ids:
        try:
            lineup = optimize_team_lineup(
                league_state,
                forecasts,
                team_id=team_id,
                as_of=forecast_as_of or league_state.as_of,
                horizon=horizon,
                allow_unfilled_slots=True,
                model_version=f"{_PRODUCT_MODEL_VERSION}:cut-protection-lineup",
            )
        except ValueError:
            continue
        protected[team_id] = frozenset(item.player_id for item in lineup.assignments)
    return protected


def build_post_trade_simulation_comparison(
    runtime: Any,
    proposal: BilateralTradeProposal,
    *,
    focal_team_id: str,
    simulation_loader: SimulationLoader,
    scenario_stage: ScenarioComputationStage = ScenarioComputationStage.CONFIRMATION,
    annual_forecast_provider: Callable[[Any], Any] | None = None,
) -> dict[str, object]:
    """Compare baseline and legal changed-roster outcomes and produce NEXT-5 disposition.

    Simulation remains authoritative for competitive outcomes. Interactive
    screening/provisional stages are explicitly non-authoritative previews; only
    confirmation or exact reuse of an unchanged canonical competitive result may
    cross materiality/disposition authority. Behavioral Intelligence may add
    directional fit evidence but cannot alter Value, Simulation or Decision truth.
    Exact repeated or concurrent changed States may reuse/share the same stage result.
    """

    total_started = monotonic()
    league_state = runtime.league_state
    forecast_evidence = runtime.forecast_evidence
    baseline = runtime.simulation_analytics
    if league_state is None:
        raise ValueError("post-trade simulation requires a loaded league state")
    if forecast_evidence is None or not forecast_evidence.league_scored_forecasts:
        raise ValueError("post-trade simulation requires current NEXT-2 forecast evidence")
    if baseline is None:
        raise ValueError("post-trade simulation requires a current NEXT-4 baseline simulation")

    from .simulation_forecasts import require_forward_simulation_evidence
    require_forward_simulation_evidence(league_state, forecast_evidence, baseline)
    scenario = apply_bilateral_trade(league_state, proposal)
    side_a_id = proposal.side_a.team_id
    side_b_id = proposal.side_b.team_id
    if focal_team_id not in {side_a_id, side_b_id}:
        raise ValueError("focal team must be one side of the trade")
    counterparty_team_id = side_b_id if focal_team_id == side_a_id else side_a_id

    from .simulation_forecasts import simulation_forecasts
    forecasts = simulation_forecasts(forecast_evidence)
    cardinal_profiles = cardinal_market_profiles(runtime.value_evidence)
    market_values = {
        asset_id: profile.market_price.distribution.mean
        for asset_id, profile in cardinal_profiles.items()
        if profile.market_price is not None
    }
    if not cardinal_profiles:
        raise ValueError("post-trade disposition requires authoritative FSFFL cardinal Value")

    protected = _projected_starter_map(scenario.after, forecasts, (side_a_id, side_b_id),
        horizon=(ForecastHorizon.REST_OF_SEASON if forecast_evidence.simulation_forward_forecasts is not None else ForecastHorizon.SEASON),
        forecast_as_of=forecast_evidence.simulation_evaluation_as_of)
    roster_resolution = resolve_mandatory_roster_cuts(
        scenario.after,
        before_state=scenario.before,
        protected_player_ids_by_team=protected,
        market_values=market_values,
    )
    legal_after = roster_resolution.league_state
    prepared = monotonic()
    changed, cache_hit, computation = run_progressive_scenario_simulation(
        league_state,
        legal_after,
        forecast_evidence,
        baseline,
        simulation_loader=simulation_loader,
        stage=scenario_stage,
    )
    from .trade_analysis_runtime import _position_comparison_and_context
    positional_context = []
    for leg in (proposal.side_a, proposal.side_b):
        _, context = _position_comparison_and_context(league_state, legal_after, forecasts,
            team_id=leg.team_id, leg=leg, baseline=baseline,
            received_assets=(proposal.side_b if leg is proposal.side_a else proposal.side_a).sends,
            horizon=(ForecastHorizon.REST_OF_SEASON if forecast_evidence.simulation_forward_forecasts is not None else ForecastHorizon.SEASON),
            forecast_as_of=forecast_evidence.simulation_evaluation_as_of)
        if context is not None:
            positional_context.append(context)
    simulated = monotonic()

    baseline_a = _utility_for_team(baseline, side_a_id)
    baseline_b = _utility_for_team(baseline, side_b_id)
    changed_a = _utility_for_team(changed, side_a_id)
    changed_b = _utility_for_team(changed, side_b_id)
    simulation_delta_a = compare_counterfactual_simulation_results(
        baseline.simulation_result,
        changed.simulation_result,
        team_id=side_a_id,
        model_version=f"{_PRODUCT_MODEL_VERSION}:simulation-delta",
    )
    simulation_delta_b = compare_counterfactual_simulation_results(
        baseline.simulation_result,
        changed.simulation_result,
        team_id=side_b_id,
        model_version=f"{_PRODUCT_MODEL_VERSION}:simulation-delta",
    )

    evaluation = evaluate_bilateral_trade_deltas(
        proposal,
        before_a=baseline_a,
        after_a=changed_a,
        before_b=baseline_b,
        after_b=changed_b,
        competitive_delta_a=simulation_delta_a,
        competitive_delta_b=simulation_delta_b,
        model_version="next5-bilateral-evaluation-v1:simulated-product-view",
    )
    economics = summarize_bilateral_trade_economics(
        proposal,
        cardinal_profiles,
        model_version="next5-trade-economics-v1:fsffl-cardinal-simulated-product-view",
    )
    economic_net = calculate_bilateral_economic_net(
        economics,
        model_version="next5-economic-net-v1:fsffl-cardinal-simulated-product-view",
    )

    trade_team_resolutions = tuple(
        item
        for item in roster_resolution.resolutions
        if item.team_id in {focal_team_id, counterparty_team_id}
    )
    roster_adjusted_market_net = adjust_bilateral_market_net_for_mandatory_cuts(
        economic_net,
        trade_team_resolutions,
    )

    concentration = summarize_package_concentration(proposal, market_values)
    package_economics = assess_package_economics(
        concentration,
        prior=live_bounded_package_premium_prior(as_of=proposal.as_of),
    )
    materiality_policy = live_bounded_materiality_policy(as_of=proposal.as_of)
    decision = None
    negotiation = None
    strategic_context = None
    material_assessment = None
    disposition = None
    if computation.authoritative:
        decision = classify_bilateral_trade_decision(
            evaluation,
            model_version="next5-bilateral-decision-v2:simulated-product-view",
        )
        negotiation = assess_negotiation_feasibility(
            decision,
            focal_team_id=focal_team_id,
        )
        strategic_context = attach_owner_strategy(decision)
        material_assessment = assess_bilateral_materiality(
            evaluation,
            economic_net,
            competitive_policy=materiality_policy.competitive,
            economic_policy=materiality_policy.economic,
            roster_adjusted_market_net=roster_adjusted_market_net,
            model_version="next5-material-assessment-v3:simulated-product-view",
        )
        disposition = decide_trade_disposition(
            material_assessment,
            negotiation,
            strategic_context,
            focal_team_id=focal_team_id,
            package_economics=package_economics,
            model_version=(
                "next5-trade-disposition-v5:"
                "intrinsic-action-facing-simulated-product-view"
            ),
        )

    simulation_delta_by_team = {
        side_a_id: simulation_delta_a,
        side_b_id: simulation_delta_b,
    }
    comparisons = []
    focal_scenario_delta = None
    for team_id in (focal_team_id, counterparty_team_id):
        baseline_utility = _utility_for_team(baseline, team_id)
        changed_utility = _utility_for_team(changed, team_id)
        delta = compare_team_utility_vectors(
            baseline_utility,
            changed_utility,
            competitive_override=simulation_delta_by_team[team_id],
            model_version=f"{_PRODUCT_MODEL_VERSION}:team-delta",
        )
        if team_id == focal_team_id:
            focal_scenario_delta = delta
        comparisons.append(delta.model_dump(mode="json"))

    decision_dimensions = None
    missing_dimensions: tuple[str, ...]
    decision_complete = False
    if computation.authoritative and material_assessment is not None:
        decision_dimensions = build_trade_decision_dimensions(
            focal_team_id=focal_team_id,
            scenario_delta=focal_scenario_delta,
            economic_net=economic_net,
            roster_adjusted_market_net=roster_adjusted_market_net,
            material_assessment=material_assessment,
            position_strength=None,
            simulation_backed=True,
        )
        missing_dimensions = tuple(
            decision_dimensions["confidence"]["missing_dimensions"]
        )
        decision_complete = not missing_dimensions
        completeness_status = (
            "complete_simulation_backed"
            if decision_complete
            else "simulation_backed_incomplete"
        )
        decision_scope = (
            "complete_trade_disposition"
            if decision_complete
            else "simulation_backed_trade_disposition_incomplete"
        )
    else:
        missing_dimensions = ("authoritative_50000_simulation_confirmation",)
        completeness_status = "non_authoritative_scenario_preview"
        decision_scope = "competitive_preview_only"

    counterparty_profile = cached_behavior_profile_for_team(
        league_state,
        counterparty_team_id,
    )
    focal_profile = cached_behavior_profile_for_team(league_state, focal_team_id)
    behavioral_fit = build_trade_behavioral_fit(
        runtime,
        proposal,
        focal_team_id=focal_team_id,
        counterparty_profile=counterparty_profile,
        focal_owner_id=focal_profile.owner_id if focal_profile is not None else None,
    )
    from .owner_history_runtime import build_trade_owner_history
    owner_history=build_trade_owner_history(runtime,proposal,
        profiles={focal_team_id:focal_profile,counterparty_team_id:counterparty_profile})
    annual_lineups = None
    annual_source = None
    cut_names = None
    if annual_forecast_provider is not None and computation.authoritative:
        cut_ids = {cut.player_id for row in trade_team_resolutions for cut in row.cuts}
        cut_names = {p.player_id: p.full_name for p in league_state.players if p.player_id in cut_ids}
        try:
            from .qualified_y23_continuity import display_y23_source
            from .trade_annual_lineup import annual_trade_lineups
            annual_forecast = annual_forecast_provider(runtime)
            annual_source = display_y23_source(runtime, annual_forecast)
            annual_lineups = annual_trade_lineups(
                league_state, legal_after, annual_forecast,
                (side_a_id, side_b_id))
        except Exception as exc:
            # Presentation evidence is optional; it may not interrupt evaluation.
            _logger.warning("Trade annual lineup presentation unavailable: %s", type(exc).__name__)
    postprocessed = monotonic()
    _logger.info(
        "FSFFL post-trade Simulation phases preparation=%.3fs simulation_or_reuse=%.3fs postprocessing=%.3fs total=%.3fs cache_hit=%s state=%s",
        prepared - total_started,
        simulated - prepared,
        postprocessed - simulated,
        postprocessed - total_started,
        cache_hit,
        legal_after.state_id,
    )

    return {
        "focal_team_id": focal_team_id,
        "counterparty_team_id": counterparty_team_id,
        "state_id_before": scenario.before.state_id,
        "state_id_after_trade": scenario.after.state_id,
        "state_id_after": legal_after.state_id,
        "forecast_input": {
            "basis": forecast_evidence.simulation_basis or forecast_evidence.evidence_basis,
            "source_state_id": forecast_evidence.simulation_source_state_id,
            "horizon": "rest_of_season" if forecast_evidence.simulation_forward_forecasts is not None else "season",
            "evaluation_as_of": forecast_evidence.simulation_evaluation_as_of.isoformat() if forecast_evidence.simulation_evaluation_as_of else league_state.as_of.isoformat(),
        },
        "baseline_simulation_count": baseline.simulation_result.simulation_count,
        "scenario_simulation_count": changed.simulation_result.simulation_count,
        "scenario_cache_hit": cache_hit,
        "scenario_computation": computation.model_dump(mode="json"),
        "decision_completeness": {
            "status": completeness_status,
            "simulation_backed": True,
            "final_disposition_available": decision_complete,
            "decision_scope": decision_scope,
            "missing_authorities": missing_dimensions,
        },
        "decision_dimensions": decision_dimensions,
        "team_deltas": comparisons,
        "competitive_snapshots_by_team": {
            side_a_id: competitive_snapshots(baseline_a, changed_a),
            side_b_id: competitive_snapshots(baseline_b, changed_b),
        },
        **({"trade_annual_lineups": annual_lineups, "trade_cut_names": cut_names,
            "trade_annual_source": annual_source}
           if annual_forecast_provider is not None else {}),
        "positional_context": positional_context,
        "simulation_counterfactual_deltas": [
            simulation_delta_by_team[team_id].model_dump(mode="json")
            for team_id in (focal_team_id, counterparty_team_id)
        ],
        "roster_legality": [item.model_dump(mode="json") for item in trade_team_resolutions],
        "evaluation": evaluation.model_dump(mode="json"),
        "decision": (
            decision.model_dump(mode="json") if decision is not None else None
        ),
        "negotiation": (
            negotiation.model_dump(mode="json")
            if negotiation is not None
            else None
        ),
        "economics": economics.model_dump(mode="json"),
        "economic_net": economic_net.model_dump(mode="json"),
        "roster_adjusted_market_net": roster_adjusted_market_net.model_dump(mode="json"),
        "package_concentration": concentration.model_dump(mode="json"),
        "package_economics": package_economics.model_dump(mode="json"),
        "materiality_policy": materiality_policy.model_dump(mode="json"),
        "material_assessment": (
            material_assessment.model_dump(mode="json")
            if material_assessment is not None
            else None
        ),
        "disposition": (
            disposition.model_dump(mode="json") if disposition is not None else None
        ),
        "owner_history": owner_history,
        "behavioral_fit": behavioral_fit.model_dump(mode="json") if behavioral_fit is not None else None,
        "availability": {
            "competitive_outcomes": True,
            "final_trade_disposition": decision_complete and computation.authoritative,
        },
        "authority": {
            "state_transition": "NEXT-5 Trade Decision",
            "mandatory_roster_cuts": "NEXT-5 Trade Decision",
            "market_value": "NEXT-3 Value",
            "intrinsic_franchise_value": "NEXT-3 Value, consumed once by NEXT-5 materiality/disposition",
            "competitive_outcomes": "NEXT-4 Simulation",
            "competitive_delta": "NEXT-4 Simulation common-world comparison when replay/topology coordinates match",
            "scenario_delta": "NEXT-4 Team Utility consumes Simulation competitive delta and adds non-competitive channels",
            "decision_dimensions": "presentation/API contract over existing source authorities; no weighting or blending",
            "materiality_and_disposition": "NEXT-5 Trade Decision",
            "package_economic_guard": "NEXT-5 Trade Decision bounded provisional prior",
            "behavioral_fit": "Behavioral Intelligence directional inference only",
            "scenario_cache": "performance-only exact-result reuse",
            "scenario_computation": (
                "screening/provisional are explicitly non-authoritative; "
                "confirmation or exact canonical reuse is authoritative"
            ),
            "acceptance": "not calibrated or numerically estimated",
            "presentation_calculation": False,
        },
        "model_version": _PRODUCT_MODEL_VERSION,
    }
