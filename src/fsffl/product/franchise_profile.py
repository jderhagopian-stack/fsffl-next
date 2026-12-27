"""Optional franchise presentation; never a source for Search or Decision."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from math import isfinite
import logging
import os
from typing import Callable

from fastapi import Depends, HTTPException, Response

from fsffl.forecast.future_contract import CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE, FutureForecastContract
from fsffl.forecast.models import ForecastHorizon
from fsffl.persistence.contracts import ArtifactKey, ReusableArtifactRecord, canonical_fingerprint, utc_now
from fsffl.state.postseason import verified_path
from fsffl.team_utility.simulation import resolved_playoff_rules_from_league_state

from .franchise_profile_lineup import optimize_roster_expectations
from .qualified_y23_continuity import VERSION as QUALIFIED_VERSION, display_y23_source

VERSION = "franchise-profile-v1"
# Preserve the response schema but reject profiles computed with slot-based eligibility.
ARTIFACT_VERSION = "franchise-profile-v3-projected-bench"
FEATURE_ENV = "FSFFL_FRANCHISE_PROFILE_BETA"
LOG = logging.getLogger("fsffl.product.franchise_profile")


def enabled(user_id):
    """Explicitly opt in the single authenticated private-beta owner."""
    return (os.getenv(FEATURE_ENV) == "1" and bool(user_id)
            and user_id == os.getenv("FSFFL_BETA_USERNAME"))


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



def probability(row, name):
    if row is None or getattr(row, name.replace("_probability", "_unavailability_reason"), None):
        return None
    value = getattr(row, name, None)
    return value if isinstance(value, (int, float)) and isfinite(value) and 0 <= value <= 1 else None


def current_label(berth, title, titles, size, proven):
    if proven == "eliminated_by_record":
        return "Eliminated"
    if berth is None:
        if proven == "qualified_by_record":
            return "Playoff berth clinched"
        return "Playoff outlook unavailable"
    if title is not None and size > 1 and len(titles) == size:
        if title == titles[0] and title >= 2 / size and title - titles[1] >= .05:
            return "Championship Favorite"
    if title is not None and size > 0 and title >= 1 / size:
        return "Contender"
    if proven == "qualified_by_record" or berth >= .10:
        return "Playoff Challenger"
    if berth == 0:
        return "No qualifying simulations"
    return "Long Shot"


def _playoff_results(state):
    """Summarize only the same verified championship path used by League Atlas."""
    if not state.winners_bracket:
        return {}
    rules = resolved_playoff_rules_from_league_state(state)
    games = verified_path(state, rules)
    if not games:
        return {}
    results = {}
    for game in sorted(games, key=lambda g: g.week):
        rounds_left = len(rules.round_weeks) - rules.round_weeks.index(game.week)
        round_name = {1: "championship", 2: "semifinal"}.get(rounds_left, "playoff game")
        for team, points, against in (
            (game.left, game.left_points, game.right_points),
            (game.right, game.right_points, game.left_points),
        ):
            if team is None:
                continue
            if game.winner is None:
                upcoming = f"Week {game.week} {round_name}"
                results[team] = f"{results[team]} · {upcoming}" if team in results else upcoming
            else:
                result = "win" if game.winner == team else "loss"
                if rounds_left == 1:
                    result = f"championship {result}"
                results[team] = f"Week {game.week} {result} {points:.2f}–{against:.2f}"
    return results


def _present_current_season(payload, state):
    """Read through pre-existing profiles without rewriting the saved publication."""
    results = _playoff_results(state)
    teams = []
    for team in payload["teams"]:
        current = team["current"]
        result = results.get(team["team_id"])
        if result:
            current = {**current, "postseason": result}
        elif current.get("clinched") and current.get("berth") is None:
            current = {**current, "label": "Playoff berth clinched"}
        teams.append({**team, "current": current})
    return {**payload, "teams": teams}


def dynasty_label(rank1, rank2, size):
    if rank1 is None or rank2 is None or size < 3:
        return "Dynasty outlook unavailable"
    if max(rank1, rank2) <= size // 3:
        return "Sustained Contender"
    if rank1 - rank2 >= 2:
        return "Ascending"
    if rank2 - rank1 >= 2:
        return "Declining"
    return "Stable"


def _coverage_gaps(missing, players, stress, lifted):
    """Describe the existing joint test without assigning a forecast to any gap."""
    starters = {a.player_id: a.slot.value for a in lifted.assignments} if lifted else {}
    gaps = []
    for pid in missing:
        player = players.get(pid)
        if lifted is None or pid not in stress:
            result = "untested"
        elif pid in starters:
            result = "starter"
        else:
            result = "outside"
        gaps.append(dict(player_id=pid, name=player.full_name if player else None,
                         position=player.position.value if player else None,
                         test=result, test_slot=starters.get(pid)))
    return sorted(gaps, key=lambda g: (g["test"] != "starter", g["name"] or "", g["player_id"]))


def _coverage_summary(track, size):
    # Only explain a label when the same full field supported both rankings.
    if (size < 3 or len(track) != 2
            or any(y["rank"] is None or y["comparable"] != size for y in track)):
        return None
    return dict(
        own_rank_moves=any(y["rank_from"] < y["rank"] for y in track),
        rival_rank_moves=any(y["rank_to"] > y["rank"] for y in track),
        has_gaps=any(y["coverage"]["league_missing"] for y in track),
        limited=any(y["coverage"]["league_untested"] for y in track),
    )


def _league_coverage(state, future):
    """Count published pairs in the connected player pool. Slots only group the result."""
    if (future is None or future.forecast_model_version != QUALIFIED_VERSION
            or future.evaluation_season != state.league.season
            or future.scoring_coordinate != CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE):
        return None
    paired = set.intersection(*(
        {(r.player_id, r.position) for r in future.forecasts
         if r.year_index == year and r.model_version == QUALIFIED_VERSION and isfinite(r.central_expectation)}
        for year in (2, 3)
    ))
    if not paired:
        return None
    slots = {entry.player_id: entry.slot.value for t in state.team_states for entry in t.roster}
    groups = {name: dict(covered=0, total=0) for name in ("STARTER", "BENCH", "IR", "TAXI", "UNROSTERED")}
    for player in state.players:
        if player.position.value not in ("QB", "RB", "WR", "TE"):
            continue
        slot = slots.get(player.player_id, "UNROSTERED")
        counts = groups.get(slot, groups["STARTER"])
        counts["total"] += 1
        counts["covered"] += int((player.player_id, player.position) in paired)
    return dict(years=[future.evaluation_season+1, future.evaluation_season+2], groups=groups)


def _annual(state, future):
    if (future is None or future.evaluation_season != state.league.season
            or future.scoring_coordinate != CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE):
        return {}
    teams = tuple(t.team_id for t in state.teams)
    slots = sum(r.count for r in state.league.rules.lineup if r.slot.value not in ("IR", "BENCH", "TAXI"))
    entries = sum(len(t.roster) for t in state.team_states)
    if not (0 < slots <= 12 and len(teams) <= 32 and 6 * slots * (1 << slots) * entries <= 32_000_000):
        return {}
    players = {p.player_id: p for p in state.players}
    # Dynasty Outlook measures currently owned players, not today's fantasy
    # active roster. NFL availability and role are reflected in the forecasts.
    active = {t.team_id: tuple(x.player_id for x in t.roster) for t in state.team_states}
    rostered = set().union(*map(set, active.values()))
    results = {}
    for idx in (2, 3):
        y = state.league.season + idx - 1
        means = {x.player_id: x.central_expectation for x in future.forecasts
                 if x.year_index == idx and x.player_id in players and players[x.player_id].position == x.position
                 and isfinite(x.central_expectation)}
        if not means:
            continue
        pools = {}
        for pid in rostered & means.keys():
            pools.setdefault(players[pid].position, []).append(means[pid])
        ceilings = {p: sorted(vals)[int(.75 * (len(vals) - 1))] for p, vals in pools.items() if len(vals) >= 4}
        stress = {**means, **{pid:ceilings[players[pid].position] for pid in rostered-means.keys()
                 if pid in players and players[pid].position in ceilings}}
        def opt(tid, m, excluded=frozenset()):
            return optimize_roster_expectations(state, m, team_id=tid, as_of=state.as_of,
                    horizon=ForecastHorizon.MULTI_YEAR, excluded_player_ids=excluded, allow_unfilled_slots=True,
                    include_fantasy_reserve_slots=True)
        base, upside, out = {}, {}, {}
        for tid in teams:
            if tid not in active:
                continue
            line = opt(tid, means)
            missing = len(line.missing_forecast_player_ids)
            row = dict(year=y, expected_points=None, forecasts_missing=missing, active=len(active[tid]),
                       rank=None, rank_from=None, rank_to=None, comparable=None, starter_loss=None, depth_test_name=None,
                       starters=[], bench=[])
            out[tid] = row
            complete = not line.unfilled_slots and bool(line.assignments)
            lifted = None
            if complete:
                lifted = opt(tid, stress) if missing else line
            row["coverage"] = dict(
                gaps=_coverage_gaps(line.missing_forecast_player_ids, players, stress, lifted),
                passing_team_ids=[],
            )
            if not complete:
                continue
            row["expected_points"] = line.expected_points
            row["starters"] = [dict(slot=a.slot.value, slot_index=a.slot_index, name=players[a.player_id].full_name,
                                    points=a.expected_points) for a in line.assignments]
            # Bench is the rest of this year's forecasted roster, not today's
            # fantasy BENCH slots. Uncovered players stay in coverage notes.
            position_order = {"QB": 0, "RB": 1, "WR": 2, "TE": 3}
            row["bench"] = [
                dict(position=players[pid].position.value, name=players[pid].full_name, points=means[pid])
                for pid in sorted(
                    line.bench_player_ids,
                    key=lambda pid: (position_order.get(players[pid].position.value, 4), -means[pid], pid),
                )
            ]
            top = max(line.assignments, key=lambda a: a.expected_points)
            relief = opt(tid, means, frozenset((top.player_id,)))
            row["starter_loss"] = max(0., line.expected_points - relief.expected_points) if not relief.unfilled_slots else None
            row["depth_test_name"] = players[top.player_id].full_name
            base[tid] = line.expected_points
            upside[tid] = max(lifted.expected_points, line.expected_points)
        league_missing = sum(r["forecasts_missing"] for r in out.values())
        league_untested = sum(g["test"] == "untested" for r in out.values() for g in r["coverage"]["gaps"])
        for row in out.values():
            row["coverage"].update(league_missing=league_missing, league_untested=league_untested)
        def rank(value, peers):
            return 1 + sum(p > value+1e-8 for p in peers)
        for tid, value in base.items():
            out[tid]["coverage"]["passing_team_ids"] = [
                t for t in base if t != tid and base[t] <= value+1e-8 < upside[t]
            ]
            out[tid].update(rank=rank(value, base.values()), comparable=len(base),
                rank_from=rank(upside[tid], (v for t,v in base.items() if t!=tid)),
                rank_to=rank(value,(v for t,v in upside.items() if t in base and t!=tid)))
        results[y] = out
    return results


def build_profile(runtime, future=None):
    state = runtime.league_state
    gen = runtime.publication_generation_id
    if state is None or not gen or not runtime.selected_team_id:
        return None
    state_id = state.state_id
    teams = state.teams
    sim = runtime.simulation_analytics
    outcomes = {}
    if (sim is not None and sim.league_view.context.league_state_id == state_id
            and sim.league_view.context.league_id == state.league.league_id):
        outcomes = {r.team_id: r for r in sim.simulation_result.outcomes}
    proofs = qualification_bounds(state)
    title_chances = sorted((v for t in teams if (v := probability(outcomes.get(t.team_id), "championship_probability")) is not None),
                           reverse=True)
    windows = _annual(state, future)
    capital, firsts = Counter(), Counter()
    unavailable_rights = set(state.unconfirmed_pick_ids())
    picks = {p.pick_id:p for p in state.draft_picks}
    for row in state.pick_ownership:
        if row.pick_id not in unavailable_rights and row.pick_id in picks:
            capital[row.owner_team_id] += 1
            if picks[row.pick_id].round == 1:
                firsts[row.owner_team_id] += 1
    rows = []
    for t in teams:
        tid = t.team_id
        race = outcomes.get(tid)
        berth = probability(race, "playoff_probability")
        title = probability(race, "championship_probability")
        bye = probability(race, "bye_probability")
        proven = proofs.get(tid)
        track = [w[tid] for w in windows.values() if tid in w]
        direction = "Dynasty outlook unavailable"
        provisional = True
        if len(track) == 2 and all(r["rank"] is not None for r in track):
            a,b = track
            if a["comparable"] == b["comparable"] == len(teams):
                direction = dynasty_label(a["rank"], b["rank"], len(teams))
                provisional = any(dynasty_label(i,j,len(teams)) != direction
                    for i in range(a["rank_from"],a["rank_to"]+1)
                    for j in range(b["rank_from"],b["rank_to"]+1))
            else:
                direction = "Incomplete league comparison"
        rows.append(dict(team_id=tid, team_name=t.display_name,
            current=dict(label=current_label(berth,title,title_chances,len(teams),proven), berth=berth,title=title,bye=bye,
                         clinched=proven=="qualified_by_record", eliminated=proven=="eliminated_by_record",
                         trials=sim.simulation_result.simulation_count if race is not None else None),
            dynasty=dict(label=direction, provisional=provisional, years=track,
                         coverage=_coverage_summary(track, len(teams))),
            rights=capital[tid], firsts=firsts[tid]))
    source = display_y23_source(runtime, future)
    return dict(status="ready",version=VERSION,league_id=state.league.league_id,league_state_id=state_id,
                publication_generation_id=gen,managed_team_id=runtime.selected_team_id,as_of=state.as_of.isoformat(),
                future_source=source,teams=rows,
                annual_coverage=_league_coverage(state, future) if source and source["status"] == "qualified" else None)


def _key(user_id, runtime):
    state=runtime.league_state
    return ArtifactKey(artifact_kind="runtime_franchise_profile",scope_kind="user_league_franchise_profile",
        scope_id=canonical_fingerprint(user_id,state.league.league_id,runtime.selected_team_id),
        input_fingerprint=canonical_fingerprint(state.state_id,runtime.publication_generation_id),model_version=ARTIFACT_VERSION)


def save_profile(persistence, user_id, runtime, future):
    if (persistence is None or user_id != runtime.user_id or not enabled(user_id)
            or runtime.league_state is None or not runtime.publication_generation_id or not runtime.selected_team_id):
        return
    try:
        payload = build_profile(runtime, future)
        if payload is not None:
            persistence.put_artifact(ReusableArtifactRecord(key=_key(user_id,runtime),payload=payload,computed_at=utc_now()))
    except Exception as exc:
        # Profile is optional and does not own/rollback the core publication.
        LOG.warning("Optional franchise profile publish failed type=%s", type(exc).__name__)


def load_profile(persistence,user_id,runtime):
    if (persistence is None or not enabled(user_id) or user_id!=runtime.user_id or runtime.league_state is None
            or not runtime.selected_team_id or not runtime.publication_generation_id):
        return None
    record=persistence.get_reusable_artifact(_key(user_id,runtime))
    if record is None:
        return None
    payload=record.payload
    if (payload.get("version")==VERSION and payload.get("league_id")==runtime.league_state.league.league_id
            and payload.get("league_state_id")==runtime.league_state.state_id
            and payload.get("publication_generation_id")==runtime.publication_generation_id
            and payload.get("managed_team_id")==runtime.selected_team_id):
        return _present_current_season(payload, runtime.league_state)
    return None


def read_exact_saved_future(persistence, runtime, model_version, producer_version):
    """Startup reads an already retained, exact input contract; never invokes Forecast."""
    from .player_intelligence import PLAYER_FUTURE_FORECAST_CONTINUITY_ARTIFACT_KIND, PLAYER_FUTURE_FORECAST_CONTINUITY_SCOPE_KIND
    state,evidence = runtime.league_state,runtime.forecast_evidence
    if persistence is None or state is None or evidence is None:
        return None
    row = persistence.get_latest_reusable_artifact(
        artifact_kind=PLAYER_FUTURE_FORECAST_CONTINUITY_ARTIFACT_KIND,
        scope_kind=PLAYER_FUTURE_FORECAST_CONTINUITY_SCOPE_KIND,scope_id=state.state_id,model_version=model_version)
    if row is None:
        return None
    p=row.payload
    at=evidence.runtime_result.evaluation_as_of
    if (p.get("league_id")!=state.league.league_id or p.get("league_state_id")!=state.state_id
            or p.get("season")!=state.league.season or p.get("evidence_model_version")!=evidence.model_version
            or p.get("rules_fingerprint")!=canonical_fingerprint(state.league.rules.model_dump(mode="json"))
            or at>state.as_of or datetime.fromisoformat(p["evaluation_as_of"])!=at):
        return None
    contract=FutureForecastContract.model_validate(p.get("contract"))
    return contract if contract.forecast_model_version==producer_version else None


def install_franchise_profile_route(app, store, persistence, require_user: Callable):
    @app.get("/api/franchise-profile")
    def profile(state_id: str, publication_generation_id: str, response: Response, user_id: str=Depends(require_user)):
        response.headers["Cache-Control"]="private, no-store"
        if not enabled(user_id):
            return {"status":"disabled"}
        runtime=store.get(user_id)
        if (runtime.league_state is None or runtime.league_state.state_id!=state_id
                or runtime.publication_generation_id!=publication_generation_id):
            raise HTTPException(409,"The active franchise publication has changed")
        try:
            payload=load_profile(persistence,user_id,runtime)
        except Exception as exc:
            LOG.warning("Optional franchise profile read failed type=%s",type(exc).__name__)
            payload=None
        return payload if payload is not None else {"status":"unavailable"}
