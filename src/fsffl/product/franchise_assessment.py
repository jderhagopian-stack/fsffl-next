"""Read-only franchise interpretation composed inside an existing publication."""

from collections import Counter
from math import isfinite, sqrt
from statistics import median

from fsffl.forecast.current_normalization import canonical_season_window
from fsffl.forecast.future_contract import CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
from fsffl.forecast.models import ForecastHorizon, ForecastMetric
from fsffl.team_utility.competitive_state import (
    classify_calculated_competitive_state,
    derive_league_relative_competitive_state_policy,
)
from fsffl.team_utility.lineup import optimize_roster_expectations
from fsffl.team_utility.simulation import resolved_playoff_rules_from_league_state

from .opportunity_posture import current_competitive_outcomes

SURFACE = "franchise_intelligence"
VERSION = "franchise-assessment-v1"


def read_published_assessment(loader, user_id, runtime):
    """Require the same selected account, State and edition for every consumer."""
    state = runtime.league_state
    generation = runtime.publication_generation_id
    if loader is None or state is None or not generation:
        return None
    payload = loader(user_id, runtime, SURFACE)
    if (
        not payload
        or payload.get("assessment_version") != VERSION
        or payload.get("league_state_id") != runtime.league_state_id
        or payload.get("league_id") != state.league.league_id
        or payload.get("publication_generation_id") != generation
    ):
        return None
    return payload


def qualification_bounds(state):
    """Sufficient proofs under top-N overall standings. Ties never prove elimination."""
    rules = resolved_playoff_rules_from_league_state(state)
    end = state.league.rules.fantasy_regular_season_end_week
    if (
        not rules
        or rules.qualification_unavailability_reason()
        or not end
        or rules.playoff_team_count > len(state.teams)
        or len(state.teams) != state.league.rules.team_count
    ):
        return {}
    field = {t.team_id for t in state.teams}
    cutoff = min(state.completed_through_week or 0, end)
    games = Counter()
    wins = Counter()
    for game in state.matchups:
        if not 1 <= game.week <= end:
            continue
        if (
            max(game.provenance.effective_at, game.provenance.retrieved_at)
            > state.as_of
        ):
            return {}
        a, b = game.team_a_id, game.team_b_id
        if a not in field or b not in field or a == b:
            return {}
        games[game.week, a] += 1
        games[game.week, b] += 1
        if game.week <= cutoff:
            x, y = game.team_a_points, game.team_b_points
            if x is None or y is None or not (isfinite(x) and isfinite(y)):
                return {}
            wins[a] += 1 if x > y else 0.5 if x == y else 0
            wins[b] += 1 if y > x else 0.5 if x == y else 0
    if any(games[w, t] != 1 for t in field for w in range(1, end + 1)):
        return {}
    result = {}
    for t in field:
        maximum = wins[t] + end - cutoff
        ahead = sum(wins[o] > maximum for o in field if o != t)
        can_reach = sum(wins[o] + end - cutoff >= wins[t] for o in field if o != t)
        if ahead >= rules.playoff_team_count:
            result[t] = "eliminated_by_record"
        elif can_reach < rules.playoff_team_count:
            result[t] = "qualified_by_record"
    return result


def season_lineups(state, means, spread, year):
    """Fixed State with separately optimized annual lineups. No free agents or future picks."""
    rows = {}
    names = {player.player_id: player.full_name for player in state.players}
    rostered_teams = {team.team_id for team in state.team_states}
    for team in state.teams:
        if team.team_id not in rostered_teams:
            rows[team.team_id] = dict(
                season=year,
                expected_points=None,
                status="missing_roster",
                missing_player_ids=[],
                starters=[],
                assignments=[],
                missing_roster_forecasts=None,
                unfilled_slots=None,
                sd_upper_bound=None,
            )
            continue
        lineup = optimize_roster_expectations(
            state,
            means,
            team_id=team.team_id,
            as_of=state.as_of,
            horizon=ForecastHorizon.SEASON
            if year == state.league.season
            else ForecastHorizon.MULTI_YEAR,
            allow_unfilled_slots=True,
        )
        selected = [slot.player_id for slot in lineup.assignments]
        covered = not lineup.unfilled_slots and bool(selected)
        rows[team.team_id] = dict(
            season=year,
            expected_points=lineup.expected_points if covered else None,
            missing_roster_forecasts=len(lineup.missing_forecast_player_ids),
            unfilled_slots=len(lineup.unfilled_slots),
            missing_player_ids=list(lineup.missing_forecast_player_ids),
            starters=selected,
            assignments=[
                dict(
                    player_id=a.player_id,
                    name=names[a.player_id],
                    slot=a.slot.value,
                    slot_index=a.slot_index,
                    points=a.expected_points,
                )
                for a in lineup.assignments
            ],
            status="insufficient_lineup"
            if not covered
            else "covered_players_only"
            if lineup.missing_forecast_player_ids
            else "complete",
            # Triangle inequality bounds the SD of this fixed selected lineup for any covariance structure.
            sd_upper_bound=sum(spread[p] for p in selected)
            if covered and all(p in spread for p in selected)
            else None,
        )
    if rows and all(r["status"] == "complete" for r in rows.values()):
        for row in rows.values():
            row["rank"] = 1 + sum(
                r["expected_points"] > row["expected_points"] for r in rows.values()
            )
    return rows


def fixed_roster_windows(runtime, future):
    state = runtime.league_state
    year = state.league.season
    output = {}
    evidence = runtime.forecast_evidence
    if evidence is None or evidence.runtime_result.evaluation_as_of > state.as_of:
        return output
    eligible = {p.player_id: p.position for p in state.players}
    season_window = canonical_season_window(year)
    current = {}
    ambiguous = set()
    for row in evidence.league_scored_forecasts:
        if (
            row.metric != ForecastMetric.FANTASY_POINTS
            or row.horizon != ForecastHorizon.SEASON
            or row.as_of > state.as_of
        ):
            continue
        if (
            eligible.get(row.player_id) == row.position
            and (row.period_start, row.period_end) == season_window
            and isfinite(row.distribution.mean)
        ):
            prior = current.get(row.player_id)
            if prior is None or row.as_of > prior.as_of:
                current[row.player_id] = row
                ambiguous.discard(row.player_id)
            elif row.as_of == prior.as_of and row.distribution != prior.distribution:
                ambiguous.add(row.player_id)
    for player_id in ambiguous:
        del current[player_id]
    if current:
        output[year] = season_lineups(
            state,
            {p: r.distribution.mean for p, r in current.items()},
            {
                p: r.distribution.stddev
                for p, r in current.items()
                if r.distribution.stddev is not None and isfinite(r.distribution.stddev)
            },
            year,
        )
    if (
        not future
        or future.evaluation_season != year
        or future.scoring_coordinate != CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
    ):
        return output
    for offset in (2, 3):
        rows = {
            r.player_id: r
            for r in future.forecasts
            if r.year_index == offset
            and eligible.get(r.player_id) == r.position
            and isfinite(r.central_expectation)
        }
        if not rows:
            continue
        spread = {}
        for p, row in rows.items():
            if row.stddev is not None and isfinite(row.stddev):
                spread[p] = row.stddev
            elif row.scenarios:
                spread[p] = sqrt(
                    sum(
                        s.probability
                        * (s.fantasy_points - row.central_expectation) ** 2
                        for s in row.scenarios
                    )
                )
        output[year + offset - 1] = season_lineups(
            state,
            {p: r.central_expectation for p, r in rows.items()},
            spread,
            year + offset - 1,
        )
    return output


def build_assessment(runtime, future=None):
    """Compose one immutable publication surface. Invoked during promotion only."""
    state = runtime.league_state
    ids = {t.team_id for t in state.teams}
    simulation = runtime.simulation_analytics
    views = {}
    outcomes = {o.team_id: o for o in current_competitive_outcomes(runtime)}
    if outcomes:
        views = {
            v.team_id: v
            for v in simulation.team_views
            if v.context.league_state_id == runtime.league_state_id
            and v.context.league_id == state.league.league_id
        }
    title = {
        tid: o.championship_probability
        for tid, o in outcomes.items()
        if o.championship_probability is not None
        and not o.championship_unavailability_reason
    }
    race_policy = None
    if outcomes and all(
        row.playoff_probability is not None for row in outcomes.values()
    ):
        race_policy = derive_league_relative_competitive_state_policy(
            tuple(outcomes.values()), as_of=state.as_of, positive_support=True
        )
    bounds = qualification_bounds(state)
    rules = resolved_playoff_rules_from_league_state(state)
    # The existing exact assignment uses a slot bitmask. Bound additional work
    # for unusual formats; the race assessment can still publish independently.
    slots = sum(
        r.count
        for r in state.league.rules.lineup
        if r.slot.value not in ("IR", "BENCH", "TAXI")
    )
    roster_count = sum(len(team.roster) for team in state.team_states)
    bounded = (
        0 < slots <= 12
        and len(ids) <= 32
        and 3 * roster_count * slots * (1 << slots) <= 32_000_000
    )
    windows = fixed_roster_windows(runtime, future) if bounded else {}
    picks = Counter()
    uncertain = state.unconfirmed_pick_ids()
    for own in state.pick_ownership:
        if own.pick_id not in uncertain:
            picks[own.owner_team_id] += 1
    rosters = {
        team.team_id: [entry.player_id for entry in team.roster]
        for team in state.team_states
    }
    teams = []
    for t in state.teams:
        tid = t.team_id
        outcome = outcomes.get(tid)
        playoff = (
            outcome.playoff_probability
            if outcome and not outcome.playoff_unavailability_reason
            else None
        )
        race = bounds.get(tid)
        if not race:
            race = (
                "unavailable"
                if playoff is None
                else "no_simulated_qualification"
                if playoff == 0
                else "qualified_in_all_simulations"
                if playoff == 1
                else "in_race"
            )
        track = [rows[tid] for rows in windows.values()]
        options = []
        if race == "eliminated_by_record":
            options.append("compare_future_returns")
        elif tid in title and set(title) == ids and title[tid] > median(title.values()):
            options.append("test_title_upside")
        if len(track) == 3 and all(r["status"] == "complete" for r in track):
            if track[-1]["expected_points"] < track[0]["expected_points"]:
                options.append("test_lineup_succession")
        view = views.get(tid)
        intent = (
            getattr(view, "owner_posture", None)
            if tid == runtime.selected_team_id
            else None
        )
        rooms = []
        if view:
            for row in view.position_strengths:
                if (
                    row.team_id == tid
                    and row.team_count == len(ids)
                    and row.starter_count
                    and row.strength_index is not None
                ):
                    rooms.append(
                        dict(
                            position=row.position.value,
                            index=row.strength_index,
                            rank=row.league_rank,
                            teams=row.team_count,
                        )
                    )
        band = (
            classify_calculated_competitive_state(
                outcome, race_policy, as_of=state.as_of
            )
            if race_policy
            else None
        )
        teams.append(
            dict(
                team_id=tid,
                roster_player_ids=rosters.get(tid, []),
                supported_race_band=(
                    {
                        "contender": "upper",
                        "competitive": "upper_middle",
                        "developing": "lower_middle",
                        "rebuilding": "lower",
                    }.get(band.value)
                    if band
                    else None
                ),
                position_strengths=rooms,
                race=race,
                playoff_probability=playoff,
                title_probability=title.get(tid),
                first_place_probability=outcome.first_place_probability
                if outcome
                else None,
                simulation_count=outcome.simulation_count if outcome else None,
                confirmed_rights=picks[tid],
                fixed_roster=track,
                strategic_questions=options,
                declared_posture=intent.value
                if intent and intent.value != "default_calculated"
                else None,
                behavioral_inference=None,
            )
        )
    return dict(
        status="ready",
        assessment_version=VERSION,
        league_id=state.league.league_id,
        league_state_id=runtime.league_state_id,
        as_of=state.as_of.isoformat(),
        season=state.league.season,
        teams=teams,
        race_policy_version=race_policy.model_version if race_policy else None,
        qualification_basis=rules.bracket_authority if rules else None,
        simulation_fingerprint=simulation.simulation_result.simulation_input_fingerprint
        if outcomes
        else None,
        forecast_source=runtime.forecast_evidence.model_version if windows else None,
        forecast_vintage=runtime.forecast_evidence.evidence_basis if windows else None,
        forecast_as_of=runtime.forecast_evidence.runtime_result.evaluation_as_of.isoformat()
        if windows
        else None,
        future_model=future.forecast_model_version
        if future and any(year > state.league.season for year in windows)
        else None,
        lineup_status="available"
        if windows
        else "computation_budget"
        if not bounded
        else "no_eligible_forecasts",
        replacement="Current eligible roster only. No pickups, picks, taxi promotions or IR returns.",
    )
