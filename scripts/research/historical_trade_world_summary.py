"""Research-only comparison of already admitted frozen scoring scenarios.

Does not establish source admission or reconstruct rosters; callers must do so.
Uses the canonical Simulation comparison authority, not a new model.
"""
import math
from fsffl.team_utility.simulation import compare_counterfactual_simulation_results

def summarize_worlds(before, after, fixture, team_names, trials, *,
                     require_common_regular_season=True,
                     require_common_postseason=False):
    if trials <= 0:
        raise ValueError("positive trial count required")
    if set(team_names) != {o.team_id for o in before.outcomes} or set(team_names) != {o.team_id for o in after.outcomes}:
        raise ValueError("comparison requires all league teams")
    all_delta = {}
    for tid, name in team_names.items():
        comp = compare_counterfactual_simulation_results(before, after, team_id=tid)
        baseline = next(o for o in before.outcomes if o.team_id == tid)
        scenario = next(o for o in after.outcomes if o.team_id == tid)
        if require_common_regular_season and not comp.regular_season_common_worlds:
            raise ValueError("regular-season PCG64 world pairing unverified: " + str(comp.regular_season_unavailability_reason))
        if require_common_postseason and not comp.postseason_common_worlds:
            raise ValueError("postseason PCG64 world pairing unverified: " + str(comp.postseason_unavailability_reason))
        # Cauchy–Schwarz upper bounds valid for either positive or negative
        # coupling correlation; do NOT call these measured paired standard errors.
        max_se_wins = (baseline.wins_stddev + scenario.wins_stddev) / math.sqrt(trials)
        b_title = baseline.championship_probability
        s_title = scenario.championship_probability
        title_max_se = None
        if b_title is not None and s_title is not None:
            title_max_se = (
                math.sqrt(b_title * (1 - b_title))
                + math.sqrt(s_title * (1 - s_title))
            ) / math.sqrt(trials)
        rows = [r for r in fixture["weekly_scoring"]
                if r["team_id"] == tid and r["week"] < fixture["governance"]["playoff_start_week"]]
        pre_points = math.fsum(r["baseline_mean"] for r in rows)
        post_points = math.fsum(r["scenario_mean"] for r in rows)
        p0, p1 = baseline.playoff_probability, scenario.playoff_probability
        playoff_bound = 1.96 * (math.sqrt(p0*(1-p0)) + math.sqrt(p1*(1-p1))) / math.sqrt(trials)
        if not rows:
            raise ValueError("missing regular-season scoring panel")
        all_delta[tid] = {
            "remaining_weeks": len(rows),
            "mean_points_per_remaining_week": {"baseline": pre_points / len(rows), "executed_trade": post_points / len(rows)},
            "franchise": name,
            "remaining_regular_season_points": {"baseline": pre_points, "executed_trade": post_points, "delta": post_points-pre_points},
            "baseline": {
                "expected_wins": baseline.expected_wins,
                "expected_remaining_wins": baseline.expected_remaining_wins,
                "bye_probability": baseline.bye_probability,
                "first_place_probability": baseline.first_place_probability,
                "playoff_probability": baseline.playoff_probability,
                "championship_probability": b_title,
            },
            "executed_trade": {
                "expected_wins": scenario.expected_wins,
                "expected_remaining_wins": scenario.expected_remaining_wins,
                "bye_probability": scenario.bye_probability,
                "first_place_probability": scenario.first_place_probability,
                "playoff_probability": scenario.playoff_probability,
                "championship_probability": s_title,
            },
            "competitive_delta": {
                "expected_wins": comp.expected_wins,
                "playoff_probability": comp.playoff_probability,
                "championship_probability": comp.championship_probability,
                "regular_season_comparison": comp.comparison_method,
                "championship_comparison": comp.championship_comparison_method,
                "regular_season_common_worlds": comp.regular_season_common_worlds,
                "postseason_common_worlds": comp.postseason_common_worlds,
                "regular_season_unavailability_reason": comp.regular_season_unavailability_reason,
                "postseason_unavailability_reason": comp.postseason_unavailability_reason,
            },
            "conservative_approximate_95pct_monte_carlo_halfwidth_bound": {
                "expected_wins": 1.96 * max_se_wins,
                "playoff_probability": playoff_bound,
                "championship_probability": (
                    None if title_max_se is None else 1.96 * title_max_se
                ),
            },
        }


    return all_delta
