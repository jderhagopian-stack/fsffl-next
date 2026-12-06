"""Offline, aggregate-only Franchise Intelligence controls.

rank takes a published Championship Fingerprint JSON edition with scoringRanks.
weekly takes two canonical State JSON files and the earlier Simulation JSON.
search takes an importable local replay factory (module:function) and runs one
of the paired variants in a fresh process. The factory returns the authorized
ASGI application and its matching published assessment. No account credentials,
player inventories or private observations are written by this runner.
"""

import argparse
import importlib
import json
from pathlib import Path
from statistics import mean, median
from unittest.mock import patch

from fastapi.testclient import TestClient
from fsffl.product import strategic_discovery


def rank_baselines(edition):
    panels = sorted(edition["scoringRanks"], key=lambda row: row["year"])
    result = []
    for previous, target in zip(panels, panels[1:]):
        if (
            target["year"] != previous["year"] + 1
            or not target.get("basis")
            or target["basis"] != previous["basis"]
            or target["previous"] != previous["league"]
        ):
            continue
        old = {row["slot"]: row["rank"] for row in previous["teams"]}
        new = {row["slot"]: row["rank"] for row in target["teams"]}
        if (
            not old
            or set(old) != set(new)
            or len(old) != len(previous["teams"])
            or len(new) != len(target["teams"])
        ):
            continue
        midpoint = mean(old.values())
        result.append(
            dict(
                year=target["year"],
                franchises=len(new),
                prior_rank_mae=mean(abs(new[k] - old[k]) for k in old),
                midpoint_mae=mean(abs(new[k] - midpoint) for k in old),
            )
        )
    return result


def weekly_holdout(earlier, later, simulation):
    """Use only scores available before kickoff for the season-average baseline."""
    from fsffl.persistence.runtime_cache import decode_simulation
    from fsffl.state.models import LeagueState
    from fsffl.team_utility.simulation import regular_season_matchup_chances

    prior = LeagueState.model_validate(earlier)
    outcome = LeagueState.model_validate(later)
    product = decode_simulation(simulation)
    ctx = product.league_view.context
    if not prior.completed_through_week:
        raise ValueError("No completed games for the baseline")
    week = prior.completed_through_week + 1
    field = {team.team_id for team in prior.teams}
    if (
        prior.league.league_id != outcome.league.league_id
        or prior.league.season != outcome.league.season
        or prior.league.rules != outcome.league.rules
        or prior.as_of >= outcome.as_of
        or outcome.completed_through_week is None
        or outcome.completed_through_week < week
        or ctx.league_state_id != prior.state_id
        or ctx.league_id != prior.league.league_id
        or product.scenario_preparation is None
        or field != {team.team_id for team in outcome.teams}
    ):
        raise ValueError(
            "Holdout requires like-for-like States and the earlier publication's Simulation"
        )
    weekly = {
        r.team_id: r
        for r in product.scenario_preparation.forward_weekly_scoring
        if r.week == week
    }
    past = {team: [] for team in field}
    for game in prior.matchups:
        if game.week >= week:
            continue
        for team, score in (
            (game.team_a_id, game.team_a_points),
            (game.team_b_id, game.team_b_points),
        ):
            if (
                score is not None
                and max(game.provenance.effective_at, game.provenance.retrieved_at)
                <= prior.as_of
            ):
                past[team].append(score)
    brier, even_brier, model_error, baseline_error = [], [], [], []
    for game in outcome.matchups:
        a, b = game.team_a_id, game.team_b_id
        if (
            game.week != week
            or a not in weekly
            or b not in weekly
            or not past[a]
            or not past[b]
            or game.team_a_points is None
            or game.team_b_points is None
        ):
            continue
        chances = regular_season_matchup_chances(weekly[a], weekly[b])
        if chances is None:
            continue
        actual = (
            1
            if game.team_a_points > game.team_b_points
            else 0.5
            if game.team_a_points == game.team_b_points
            else 0
        )
        brier.append((chances.home_win + 0.5 * chances.tie - actual) ** 2)
        even_brier.append((0.5 - actual) ** 2)
        for team, score in ((a, game.team_a_points), (b, game.team_b_points)):
            model_error.append(abs(weekly[team].mean_points - score))
            baseline_error.append(abs(mean(past[team]) - score))
    if not brier:
        raise ValueError("No matched held-out matchup observations")
    return dict(
        week=week,
        matchups=len(brier),
        teams=len(model_error),
        brier=mean(brier),
        even_chance_brier=mean(even_brier),
        score_mae=mean(model_error),
        prior_average_mae=mean(baseline_error),
    )


def interleave_hypotheses(lanes, questions, objective):
    complementary = (
        "compare_future_returns"
        if objective == "current_competitiveness"
        else "test_title_upside"
    )
    preferred = (
        lane
        for lane in lanes
        if complementary in questions.get(lane.counterparty.team_id, ())
    )
    seen = set()
    ordered = []
    for lane in lanes:
        if id(lane) in seen:
            continue
        ordered.append(lane)
        seen.add(id(lane))
        extra = next((item for item in preferred if id(item) not in seen), None)
        if extra is not None:
            ordered.append(extra)
            seen.add(id(extra))
    return tuple(ordered)


def search_benchmark(factory, variant):
    app, assessment = factory()
    questions = {
        row["team_id"]: row["strategic_questions"] for row in assessment["teams"]
    }
    incumbent = strategic_discovery.build_discovery_lanes

    def alternative(runtime, request, read):
        if (
            runtime.league_state.state_id != assessment["league_state_id"]
            or runtime.league_state.league.league_id != assessment["league_id"]
            or runtime.publication_generation_id
            != assessment["publication_generation_id"]
        ):
            raise ValueError(
                "Replay search and franchise assessment must share one publication"
            )
        lanes, *rest = incumbent(runtime, request, read)
        (goal,) = request.search_instructions.objectives
        return (interleave_hypotheses(lanes, questions, goal.value), *rest)

    queries = (
        ("WR", "three_year_contribution"),
        ("RB", "career_contribution"),
        ("QB", "current_competitiveness"),
    )
    report = []
    method = alternative if variant == "shadow" else incumbent
    with (
        TestClient(app) as client,
        patch.object(strategic_discovery, "build_discovery_lanes", method),
    ):
        for position, objective in queries:
            response = client.post(
                "/api/opportunities/strategic-discover",
                json=dict(
                    target_position=position,
                    max_candidates=80,
                    evaluation_budget=8,
                    search_instructions={"objectives": [objective]},
                ),
            )
            response.raise_for_status()
            body = response.json()
            progress = body["search_progress"]
            rows = [
                row for row in body["candidate_packages"] if row.get("evaluation_kind")
            ]
            groups = {
                tuple(
                    sorted(
                        asset["asset_ref"]
                        for asset in r["receive"]
                        if asset["asset_ref"].startswith("player:")
                    )
                )
                for r in rows
            }

            def ledgers(horizon):
                covered = []
                for row in rows:
                    evidence = row.get("horizon_asset_economics") or {}
                    side = next(
                        (
                            s
                            for s in ("side_a", "side_b")
                            if evidence.get(s + "_team_id") == row["focal_team_id"]
                        ),
                        None,
                    )
                    ledger = (
                        evidence.get(horizon, {}).get("roster_adjusted", {}).get(side)
                        or {}
                    )
                    if ledger.get("status") == "complete":
                        covered.append(ledger)
                return covered

            def middle(values):
                values = list(values)
                return median(values) if values else None

            three, career = ledgers("three_year"), ledgers("career")
            report.append(
                dict(
                    position=position,
                    objective=objective,
                    screens=progress["screens_this_batch"],
                    exact=progress["finalist_confirmations"],
                    shortlist=progress["shortlisted_choice_count"],
                    distinct_targets=len(groups),
                    partners=len({r["counterparty_team_id"] for r in rows}),
                    mutual_benefit=sum(
                        bool(r["display_context"].get("confirmed_mutual_benefit"))
                        for r in rows
                    ),
                    median_starter_delta=middle(
                        r["preliminary_decision_screen"]["focal"][
                            "starter_points_delta"
                        ]
                        for r in rows
                    ),
                    three_year_covered=len(three),
                    career_covered=len(career),
                    median_three_year_cut=middle(
                        x["mandatory_cut_intrinsic_cost"] for x in three
                    ),
                    median_three_year_net=middle(
                        x["roster_adjusted_intrinsic_delta"] for x in three
                    ),
                    median_career_net=middle(
                        x["roster_adjusted_intrinsic_delta"] for x in career
                    ),
                )
            )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("rank").add_argument("edition", type=Path)
    weekly = modes.add_parser("weekly")
    for name in ("earlier", "later", "simulation"):
        weekly.add_argument(name, type=Path)
    search = modes.add_parser("search")
    search.add_argument("factory")
    search.add_argument("variant", choices=["incumbent", "shadow"])
    args = parser.parse_args()
    if args.mode == "rank":
        result = rank_baselines(json.loads(args.edition.read_text()))
    elif args.mode == "weekly":
        result = weekly_holdout(
            *(
                json.loads(path.read_text())
                for path in (args.earlier, args.later, args.simulation)
            )
        )
    else:
        module, name = args.factory.split(":")
        result = search_benchmark(
            getattr(importlib.import_module(module), name), args.variant
        )
    print(json.dumps(result, indent=2))
