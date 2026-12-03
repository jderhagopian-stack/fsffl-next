"""Read-only paired historical FSFFL trade experiment on an immutable numeric fixture.

This script uses the actual NEXT-4 Simulation engine. The compact fixture was
derived from the archived Oct 1 2026 State and pre-trade Forecast (not current
rosters/projections). It reproduces all 12 archived pre/post scoring diagnostics
and both teams' source starting-lineup totals, and contains no user IDs.

This is a *model-based competitive counterfactual*, not a causal estimate from
observational outcomes, a retrospective at-time trade grade, or a Dynasty Value
calculation. The actual executed Hunter Henry cut is included.
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fsffl.team_utility.simulation import (
    CompletedMatchup,
    RegularSeasonSimulationInput,
    ScheduledMatchup,
    WeeklyTeamScoringDistribution,
    _settings_derived_playoff_rules,
    compare_counterfactual_simulation_results,
    simulate_regular_season,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/fixtures/historical_trade/bo_nix_20261001_frozen_scoring.json"
ENGINE_VERSION = "research-frozen-2026-10-01-next4-paired-scenario-v1"
FOCAL_TEAMS = {"T5": "Ball Knower", "T11": "Bing Bong Drigsy"}


def load_and_validate(path: Path = FIXTURE) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["schema_version"] != "1.0.0":
        raise ValueError("unknown frozen research fixture version")
    source = data["source"]
    asof = datetime.fromisoformat(source["source_state_asof"])
    forecast_time = datetime.fromisoformat(source["forecast_computed_at"])
    completed = datetime.fromisoformat(source["trade_completed_at"].replace("Z", "+00:00"))
    if not asof < forecast_time < completed:
        raise ValueError("State, forecast and trade completion times are not ordered")
    if source["source_state_hash"] != source["forecast_source_state_hash"]:
        raise ValueError("frozen forecast is not attached to the source State")
    if source["league_completed_through_week"] != 3:
        raise ValueError("unexpected factual completion boundary")
    if data["governance"]["playoff_teams"] != 6 or data["governance"]["playoff_start_week"] != 15:
        raise ValueError("frozen bracket settings changed")
    if data["transaction"]["mandatory_cut"] != {"team_id": "T5", "name": "Hunter Henry"}:
        raise ValueError("actual executed roster cut not preserved")
    if data["transaction"]["sends_from_T05"] != [{"type": "player", "name": "Bo Nix"}]:
        raise ValueError("actual sent asset not preserved")
    if len(data["transaction"]["sends_from_T11"]) != 4:
        raise ValueError("opposite trade package must contain two players and two picks")

    completed_matches = data["completed_matchups"]
    future_matches = data["remaining_matchups"]
    rows = data["weekly_scoring"]
    teams = {r["team_id"] for r in rows}
    expected = {"T" + str(i) for i in range(1, 13)}
    if teams != expected or len(completed_matches) != 18 or len(future_matches) != 66:
        raise ValueError("historical league schedule or member coverage mismatch")
    if len(rows) != 168:
        raise ValueError("weekly scoring panel must cover 12 teams times Weeks 4–17")
    all_keys = [(r["week"], r["team_id"]) for r in rows]
    if len(all_keys) != len(set(all_keys)):
        raise ValueError("duplicate weekly team scoring row")
    if set(all_keys) != {(week, team) for week in range(4, 18) for team in expected}:
        raise ValueError("incomplete weekly team-scoring coverage")
    match_keys = set()
    for row in completed_matches:
        if "home_points" not in row or "away_points" not in row:
            raise ValueError("completed matchup missing scored evidence")
    for row in future_matches:
        if "home_points" in row or "away_points" in row:
            raise ValueError("future score leaked into scheduled matchups")
    for row in [*completed_matches, *future_matches]:
        if row["home"] not in expected or row["away"] not in expected:
            raise ValueError("unknown fixture team")
        if row["home"] == row["away"]:
            raise ValueError("self-matchup")
        for team in (row["home"], row["away"]):
            key = (row["week"], team)
            if key in match_keys:
                raise ValueError("one team has conflicting weekly matches")
            match_keys.add(key)
        if (row in completed_matches) != (row["week"] <= 3):
            raise ValueError("future score leaked into completed matches")
    if len(match_keys) != 168:
        raise ValueError("schedule lacks all 12 teams for 14 regular weeks")
    for row in rows:
        for col in ("baseline_mean", "baseline_stddev", "scenario_mean", "scenario_stddev"):
            val = row[col]
            if not math.isfinite(val) or val < 0:
                raise ValueError("invalid fantasy scoring input")
        if row["team_id"] not in FOCAL_TEAMS:
            if (row["baseline_mean"], row["baseline_stddev"]) != (
                row["scenario_mean"], row["scenario_stddev"]
            ):
                raise ValueError("non-participant forecast changed between frozen worlds")

    v = data["validation"]
    if v["max_preteam_weekly_mean_error"] > 1e-8 or v["max_postteam_weekly_mean_error"] > 1e-8:
        raise ValueError("stored source scoring diagnostics failed parity")
    lineup = v["archived_lineup_season_points"]
    for team in ("5", "11"):
        if any(abs(lineup[team][x] - lineup[team][y]) > 1e-8
               for x, y in (("pre", "archived_pre"), ("after", "archived_post"))):
            raise ValueError("source optimized lineup parity failed")
    return data


def build_request(
    data: dict[str, Any],
    *,
    executed_trade: bool,
    trials: int,
    seed: int | None = None,
) -> RegularSeasonSimulationInput:
    if trials < 1:
        raise ValueError("simulation_count must be positive")
    source = data["source"]
    mode = "scenario" if executed_trade else "baseline"
    regular_rows = tuple(
        WeeklyTeamScoringDistribution(
            week=item["week"],
            team_id=item["team_id"],
            mean_points=item[f"{mode}_mean"],
            stddev_points=item[f"{mode}_stddev"],
            model_version=ENGINE_VERSION + ":validated-source-weekly-variance",
        )
        for item in data["weekly_scoring"] if item["week"] <= 14
    )
    playoff_rows = tuple(
        WeeklyTeamScoringDistribution(
            week=item["week"],
            team_id=item["team_id"],
            mean_points=item[f"{mode}_mean"],
            stddev_points=item[f"{mode}_stddev"],
            model_version=ENGINE_VERSION + ":validated-source-postseason-variance",
        )
        for item in data["weekly_scoring"] if item["week"] >= 15
    )
    playoff_rules = _settings_derived_playoff_rules(6, 15)
    if playoff_rules is None:
        raise ValueError("six-team bracket construction unexpectedly unavailable")
    return RegularSeasonSimulationInput(
        completed_matchups=tuple(
            CompletedMatchup(
                week=row["week"], home_team_id=row["home"], away_team_id=row["away"],
                home_points=row["home_points"], away_points=row["away_points"]
            )
            for row in data["completed_matchups"]
        ),
        schedule=tuple(
            ScheduledMatchup(
                week=row["week"], home_team_id=row["home"], away_team_id=row["away"]
            )
            for row in data["remaining_matchups"]
        ),
        weekly_scoring=regular_rows,
        playoff_weekly_scoring=playoff_rows,
        playoff_team_count=6,
        playoff_rules=playoff_rules,
        simulation_count=trials,
        seed=source["simulation_seed"] if seed is None else seed,
        rng_protocol=source["archived_baseline_run"]["rng"],
        rng_batch_size=source["archived_baseline_run"]["batch"],
        model_version=ENGINE_VERSION,
    )


def execute_paired_experiment(
    trials: int = 50_000,
    *,
    require_common_regular_season: bool = True,
    require_common_postseason: bool = False,
) -> dict[str, Any]:
    fixture = load_and_validate()
    before = simulate_regular_season(build_request(fixture, executed_trade=False, trials=trials))
    after = simulate_regular_season(build_request(fixture, executed_trade=True, trials=trials))

    all_delta = {}
    for tid, name in FOCAL_TEAMS.items():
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
        all_delta[tid] = {
            "franchise": name,
            "baseline": {
                "expected_wins": baseline.expected_wins,
                "playoff_probability": baseline.playoff_probability,
                "championship_probability": b_title,
            },
            "executed_trade": {
                "expected_wins": scenario.expected_wins,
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
                "championship_probability": (
                    None if title_max_se is None else 1.96 * title_max_se
                ),
            },
        }

    archived = fixture["source"]
    baseline_hist = {x["team"]: x for x in archived["archived_baseline_run"]["outcomes"]}
    scenario_hist = {x["team"]: x for x in archived["archived_scenario_run"]["outcomes"]}
    baseline_calc = {o.team_id: o for o in before.outcomes}
    scenario_calc = {o.team_id: o for o in after.outcomes}
    comparisons = {}
    for tid in sorted(baseline_calc):
        comparisons[tid] = {
            "archived_pre_wins": baseline_hist[tid]["wins"],
            "replayed_pre_wins": baseline_calc[tid].expected_wins,
            "archived_post_wins": scenario_hist[tid]["wins"],
            "replayed_post_wins": scenario_calc[tid].expected_wins,
            "abs_pre_wins_error": abs(baseline_hist[tid]["wins"] - baseline_calc[tid].expected_wins),
            "abs_post_wins_error": abs(scenario_hist[tid]["wins"] - scenario_calc[tid].expected_wins),
        }
    market = fixture.get("market_snapshot")
    if not market or market.get("artifact_id") != 6644:
        raise ValueError("required frozen pretrade market snapshot unavailable")
    if datetime.fromisoformat(market["as_of"].replace("Z", "+00:00")) >= datetime.fromisoformat(
        archived["trade_completed_at"].replace("Z", "+00:00")
    ):
        raise ValueError("market evidence is post-trade")
    quotes = {row["asset"]: row["market_points"] for row in market["asset_quotes"]}
    if len(quotes) != 6:
        raise ValueError("frozen market quotes incomplete")
    package_price = quotes["Cam Ward"] + quotes["Jadarian Price"] + (
        quotes["2028 second-round pick (roster 11 origin)"]
        + quotes["2029 third-round pick (roster 6 origin)"]
    )
    if (package_price != market["ball_knower"]["received"]
        or quotes["Bo Nix"] != market["ball_knower"]["sent"]
        or quotes["Hunter Henry"] != market["ball_knower"]["mandatory_release"]
        or package_price - quotes["Bo Nix"] - quotes["Hunter Henry"]
        != market["ball_knower"]["net_after_cut"]
        or quotes["Bo Nix"] - package_price != market["bing_bong"]["net"]):
        raise ValueError("frozen market transfer balance mismatch")
    return {
        "study_id": fixture["study_id"],
        "as_of": archived["source_state_asof"],
        "model_version": before.model_version,
        "simulation_count_per_world": trials,
        "seed": before.seed,
        "rng_protocol": before.rng_protocol,
        "rng_runtime_version": before.rng_runtime_version,
        "common_world_regular_season_coordinate": before.common_world_regular_season_coordinate,
        "common_world_postseason_coordinate": before.common_world_postseason_coordinate,
        "source_scoring_parity_max_error": {
            "no_trade": fixture["validation"]["max_preteam_weekly_mean_error"],
            "actual_trade": fixture["validation"]["max_postteam_weekly_mean_error"],
        },
        "teams": all_delta,
        "historical_market_value": market,
        "legacy_pre_factual_baseline_model_comparison": {
            "comparable_to_current_factual_week_model": False,
            "reason": (
                "Original Oct 1 artifacts 6643/6672 predate Simulation 2.0 "
                "PR #324, merged Oct 1 22:08 UTC, which first seeded worlds "
                "from completed factual regular-season scores. Their absolute "
                "expected wins differ because the prior model re-simulated "
                "completed weeks. This is model-era drift, not a failed "
                "frozen forecast or common-world parity check."
            ),
            "source_commit": "1e5e3ff982e0507b9dbf10fc35e07d0886996571",
            "max_abs_expected_wins_difference_due_to_noncomparable_model": max(
                max(v["abs_pre_wins_error"], v["abs_post_wins_error"]) for v in comparisons.values()
            ),
            "all_teams": comparisons,
        },
        "interpretation": (
            "This is a frozen-evidence paired NEXT-4 Simulation of two legally "
            "reconstructed roster worlds. It is a conditional model-based effect "
            "at the historical source cutoff, not realized causation. Fantasy "
            "draft-pick value is deliberately excluded from this competitive "
            "scoring simulation; independent historical market/dynasty valuations "
            "remain unresolved."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trials", type=int, default=50_000)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--require-common-postseason", action="store_true")
    args = parser.parse_args()
    result = execute_paired_experiment(
        trials=args.trials, require_common_postseason=args.require_common_postseason
    )
    content = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(content, encoding="utf-8")
    print("FSFFL NEXT historic paired simulation: " + str(args.trials) + " trials per world")
    for tid, value in result["teams"].items():
        d = value["competitive_delta"]
        print(
            f"{value['franchise']}: "
            f"wins {d['expected_wins']:+.4f}; "
            f"playoffs {100*d['playoff_probability']:+.2f}pp; "
            f"championship {100*d['championship_probability']:+.2f}pp "
            f"[regular CRN={d['regular_season_common_worlds']}; "
            f"postseason CRN={d['postseason_common_worlds']}]"
        )
    print("Old pre-#324 model absolute-wins difference (not comparable): "
          + f"{result['legacy_pre_factual_baseline_model_comparison']['max_abs_expected_wins_difference_due_to_noncomparable_model']:.5f}")
    print("Pretrade market net (FSFFL Cardinal points, including roster cut): "
          + f"Ball Knower {result['historical_market_value']['ball_knower']['net_after_cut']:+d}; "
          + f"Bing Bong {result['historical_market_value']['bing_bong']['net']:+d}")
    print("Research output: " + str(args.output) if args.output else content)


if __name__ == "__main__":
    main()
