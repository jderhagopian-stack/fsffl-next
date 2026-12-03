"""Research-only request builder for previously source-admitted historical panels.

This supports standard single-matchup leagues with 2/4/6/8 playoff teams.
Source admission, exact effective lineup week, roster reconstruction and scoring
parity remain caller responsibilities. Never use this as a PIT admission gate.
"""
from __future__ import annotations
from typing import Any
from fsffl.team_utility.simulation import (
    CompletedMatchup, RegularSeasonSimulationInput, ScheduledMatchup,
    WeeklyTeamScoringDistribution, _settings_derived_playoff_rules,
)

def build_admitted_request(
    data: dict[str, Any],
    *,
    executed_trade: bool,
    model_version: str,
    trials: int,
    seed: int | None = None,
) -> RegularSeasonSimulationInput:
    if trials < 1:
        raise ValueError("simulation_count must be positive")
    source = data["source"]
    governance = data["governance"]
    regular_end = governance["regular_season_weeks"]
    start = governance["playoff_start_week"]
    count = governance["playoff_teams"]
    if count not in (2, 4, 6, 8) or start != regular_end + 1:
        raise ValueError("unsupported historical standard bracket or schedule")
    rules = _settings_derived_playoff_rules(count, start)
    if rules is None:
        raise ValueError("historical playoff rules unavailable")
    mode = "scenario" if executed_trade else "baseline"
    regular_rows = tuple(
        WeeklyTeamScoringDistribution(
            week=item["week"],
            team_id=item["team_id"],
            mean_points=item[f"{mode}_mean"],
            stddev_points=item[f"{mode}_stddev"],
            model_version=model_version + ":validated-source-weekly-variance",
        )
        for item in data["weekly_scoring"] if item["week"] <= regular_end
    )
    playoff_rows = tuple(
        WeeklyTeamScoringDistribution(
            week=item["week"],
            team_id=item["team_id"],
            mean_points=item[f"{mode}_mean"],
            stddev_points=item[f"{mode}_stddev"],
            model_version=model_version + ":validated-source-postseason-variance",
        )
        for item in data["weekly_scoring"] if item["week"] in rules.round_weeks
    )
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
        playoff_team_count=count,
        playoff_rules=rules,
        simulation_count=trials,
        seed=source["simulation_seed"] if seed is None else seed,
        rng_protocol=source["archived_baseline_run"]["rng"],
        rng_batch_size=source["archived_baseline_run"]["batch"],
        model_version=model_version,
    )


