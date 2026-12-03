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
    cutoff = source["league_completed_through_week"]
    if not isinstance(cutoff, int) or isinstance(cutoff, bool) or not 0 <= cutoff <= regular_end:
        raise ValueError("invalid completed-week boundary")
    completed, remaining = data["completed_matchups"], data["remaining_matchups"]
    teams = {row[key] for row in (*completed, *remaining) for key in ("home", "away")}
    if len(teams) < count or not teams:
        raise ValueError("historical team coverage unavailable")
    schedule_keys = []
    for matches, is_completed in ((completed, True), (remaining, False)):
        for row in matches:
            week = row["week"]
            if not 1 <= week <= regular_end or (week <= cutoff) != is_completed:
                raise ValueError("matchup crosses factual completion boundary")
            if is_completed:
                if not {"home_points", "away_points"} <= row.keys():
                    raise ValueError("missing completed matchup scores")
            elif "home_points" in row or "away_points" in row:
                raise ValueError("future scores are forbidden")
            schedule_keys.extend((week, row[key]) for key in ("home", "away"))
    if len(schedule_keys) != len(set(schedule_keys)) or set(schedule_keys) != {
        (week, team) for week in range(1, regular_end + 1) for team in teams
    }:
        raise ValueError("requires complete single-matchup regular-season schedule")
    keys = [(row["week"], row["team_id"]) for row in data["weekly_scoring"]]
    expected = {(week, team) for week in (*range(cutoff + 1, regular_end + 1), *rules.round_weeks) for team in teams}
    if len(keys) != len(set(keys)) or set(keys) != expected:
        raise ValueError("historical scoring panel coverage mismatch")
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


