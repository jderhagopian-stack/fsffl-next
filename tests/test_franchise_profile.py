from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fsffl.forecast.future_contract import (
    CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE, FutureForecastContract, FuturePlayerHorizonForecast,
)
from fsffl.persistence.contracts import canonical_fingerprint
from fsffl.product.franchise_profile import (
    _annual, _key, build_profile, current_label, dynasty_label,
    install_franchise_profile_route, load_profile, probability, read_exact_saved_future, save_profile,
)
from fsffl.product.runtime import PrivateBetaRuntimeStore, UserRuntimeContext
from fsffl.product.webapp import require_beta_user
from fsffl.state.models import RosterSlot
from tests.test_team_utility_lineup import AS_OF, forecasts, league_state


class Cache:
    def __init__(self):
        self.records = {}
        self.durable_future = None
        self.writes = 0

    def put_artifact(self, record):
        self.writes += 1
        self.records[record.key] = record

    def get_reusable_artifact(self, key):
        return self.records.get(key)

    def get_latest_reusable_artifact(self, **kwargs):
        return self.durable_future


@pytest.fixture
def runtime():
    return UserRuntimeContext("owner", league_state(), "team:1", publication_generation_id="exact-generation")


@pytest.fixture
def future():
    coord=CONNECTED_LEAGUE_FANTASY_POINTS_COORDINATE
    rows=[]
    for y in (2,3):
        for row in forecasts():
            rows.append(FuturePlayerHorizonForecast(
                player_id=row.player_id, position=row.position, evaluation_season=2026, year_index=y,
                target_season=2025+y, central_expectation=60. if y==3 and row.player_id=="wr2" else row.distribution.mean,
                scoring_coordinate=coord, model_version="fixture", source="fixture", stddev=3.,
            ))
    return FutureForecastContract(evaluation_season=2026, scoring_coordinate=coord, forecast_model_version="fixture",
                                  forecast_source="fixture", forecasts=tuple(rows))


def test_title_threat_uses_title_not_first_place_and_elimination_requires_proof():
    assert current_label(.4,.12,[.25,.12],12,None)=="Contender"
    assert current_label(0,0,[0],12,None)=="No qualifying simulations"
    assert current_label(0,0,[0],12,"eliminated_by_record")=="Eliminated"
    assert current_label(1,.03,[.3],12,"qualified_by_record")=="Playoff Challenger"
    assert current_label(None,None,[],12,None)=="Playoff outlook unavailable"
    assert current_label(None,None,[],12,"qualified_by_record")=="Playoff berth clinched"
    assert current_label(.9,.26,[.26,.20]+[.054]*10,12,None)=="Championship Favorite"
    assert probability(SimpleNamespace(bye_probability=.2,bye_unavailability_reason="unknown"),"bye_probability") is None


def test_dynasty_label_looks_at_rank_not_annual_point_scale():
    for ranks,label in [((3,3),"Sustained Contender"),((10,11),"Stable"),((8,6),"Ascending"),((4,7),"Declining")]:
        assert dynasty_label(*ranks,12)==label


def test_annual_reoptimizes_legal_lineup_no_foreign_scoring(runtime,future):
    track=_annual(runtime.league_state,future)
    a,b=track[2027]["team:1"],track[2028]["team:1"]
    assert a["expected_points"]==99 and b["expected_points"]==139
    assert sum(row["points"] for row in b["starters"])==139
    assert a["starter_loss"] is not None or a["depth_test_name"]
    assert len(a["starters"])==4
    assert _annual(runtime.league_state,future.model_copy(update={"scoring_coordinate":"incompatible"}))=={}
    t = runtime.league_state.team_states[0]
    orders = {"qb1": RosterSlot.IR, "wr2": RosterSlot.TAXI, "qb2": RosterSlot.QB}
    roster = tuple(x.model_copy(update={"slot": orders.get(x.player_id, x.slot)}) for x in t.roster)
    st = runtime.league_state.model_copy(update={"team_states": (t.model_copy(update={"roster": roster}),)})
    held = _annual(st, future)
    # The forecast starts its best legal lineup each year; even the current
    # starting QB does not block the higher projected QB on fantasy IR.
    assert held[2027]["team:1"] == a
    assert held[2028]["team:1"] == b
    assert {r["slot"]: r["name"] for r in a["starters"]}["QB"] == "qb1"
    assert "wr2" in {r["name"] for r in b["starters"]}
    assert "wr2" not in {r["name"] for r in a["starters"]}
    assert "wr2" in {r["name"] for r in a["bench"]}
    assert "wr2" not in {r["name"] for r in b["bench"]}
    for year in (a, b):
        assert {r["name"] for r in year["starters"]}.isdisjoint({r["name"] for r in year["bench"]})
        assert all(r["position"] in {"QB", "RB", "WR", "TE"} for r in year["bench"])
    missing_taxi = future.model_copy(update={
        "forecasts": tuple(r for r in future.forecasts if r.player_id != "wr2")
    })
    missing_board = _annual(st, missing_taxi)[2028]["team:1"]
    assert missing_board["forecasts_missing"] == 1
    assert "wr2" not in {r["name"] for r in missing_board["bench"]}

    # This exception applies to the annual outlook, not current-year legality.
    from fsffl.forecast.models import ForecastHorizon
    from fsffl.product.franchise_profile_lineup import optimize_roster_expectations

    current = optimize_roster_expectations(
        st, {r.player_id: r.distribution.mean for r in forecasts()}, team_id="team:1",
        as_of=AS_OF, horizon=ForecastHorizon.SEASON,
    )
    assert current.unavailable_player_ids == ("qb1", "wr2")
    assert "qb1" not in {r.player_id for r in current.assignments}


def test_durable_future_read_fences_exact_scoring_inputs(runtime,future):
    persistence=Cache()
    ev=SimpleNamespace(model_version="previous",runtime_result=SimpleNamespace(evaluation_as_of=AS_OF))
    rt=replace(runtime,forecast_evidence=ev)
    meta=dict(league_id=rt.league_state.league.league_id,league_state_id=rt.league_state.state_id,season=2026,
        evidence_model_version=ev.model_version,evaluation_as_of=AS_OF.isoformat(),
        rules_fingerprint=canonical_fingerprint(rt.league_state.league.rules.model_dump(mode="json")),
        contract=future.model_dump(mode="json"))
    persistence.durable_future=SimpleNamespace(payload=meta)
    assert read_exact_saved_future(persistence,rt,"continuity","fixture")==future
    for field,value in [("rules_fingerprint","other"),("evidence_model_version","other"),("league_state_id","other"),
                        ("league_id","other"),("evaluation_as_of","2030-01-01T00:00:00+00:00")]:
        persistence.durable_future=SimpleNamespace(payload={**meta,field:value})
        assert read_exact_saved_future(persistence,rt,"continuity","fixture") is None
    assert persistence.writes==0


def test_profile_endpoint_default_off_auth_and_exact_generation(monkeypatch,runtime,future):
    monkeypatch.setenv("FSFFL_BETA_AUTH","1")
    monkeypatch.setenv("FSFFL_BETA_USERNAME","owner")
    monkeypatch.setenv("FSFFL_BETA_PASSWORD_SHA256",sha256(b"fixture-password").hexdigest())
    monkeypatch.delenv("FSFFL_FRANCHISE_PROFILE_BETA",raising=False)
    cache=Cache();store=PrivateBetaRuntimeStore();store._contexts[runtime.user_id]=runtime
    app=FastAPI();install_franchise_profile_route(app,store,cache,require_beta_user)
    params=dict(state_id=runtime.league_state.state_id,publication_generation_id=runtime.publication_generation_id)
    auth=("owner","fixture-password");url="/api/franchise-profile"
    with TestClient(app) as c:
        assert c.get(url,params=params).status_code==401
        assert c.get(url,params=params,auth=("owner","wrong")).status_code==401
        save_profile(cache,runtime.user_id,runtime,future);assert cache.writes==0
        assert c.get(url,params=params,auth=auth).json()=={"status":"disabled"}
        monkeypatch.setenv("FSFFL_FRANCHISE_PROFILE_BETA","1")
        assert c.get(url,params=params,auth=auth).json()=={"status":"unavailable"}
        save_profile(cache,runtime.user_id,runtime,future)
        # Older artifacts for the very same published generation were computed
        # without a projected bench and must not be returned on a restart.
        current_key = _key("owner", runtime)
        saved = cache.records.pop(current_key)
        stale_key = replace(current_key, model_version="franchise-profile-v2-owned-roster")
        cache.records[stale_key] = replace(saved, key=stale_key)
        assert c.get(url,params=params,auth=auth).json()=={"status":"unavailable"}
        cache.records[current_key] = saved
        x=c.get(url,params=params,auth=auth)
        assert x.json()["status"]=="ready" and x.headers["Cache-Control"]=="private, no-store"
        assert all("bench" in year for year in x.json()["teams"][0]["dynasty"]["years"])
        assert cache.writes==1 and store.get("owner") is runtime
        assert c.get(url,params={**params,"publication_generation_id":"old"},auth=auth).status_code==409
        assert c.get(url,params={**params,"state_id":"old"},auth=auth).status_code==409
        assert load_profile(cache,"intruder",runtime) is None
        assert load_profile(cache,"owner",replace(runtime,selected_team_id="team:2")) is None
        record=cache.records[_key("owner",runtime)]
        record.payload["managed_team_id"]="team:2"
        assert c.get(url,params=params,auth=auth).json()=={"status":"unavailable"}


def test_separate_sidecar_does_not_mutate_core_publish_inputs(monkeypatch,runtime,future):
    monkeypatch.setenv("FSFFL_BETA_USERNAME","owner")
    monkeypatch.setenv("FSFFL_FRANCHISE_PROFILE_BETA","1")
    cache=Cache()
    original=runtime.league_state.model_dump_json()
    assert build_profile(runtime,future)["publication_generation_id"]==runtime.publication_generation_id
    save_profile(cache,"owner",runtime,future)
    assert cache.writes==1
    key=next(iter(cache.records))
    assert key.artifact_kind=="runtime_franchise_profile"
    assert runtime.league_state.model_dump_json()==original


@pytest.mark.parametrize(("week", "expected"), [
    (14, {5: "Week 15 playoff game", 8: "Week 16 semifinal"}),
    (15, {5: "Week 15 win 135.00–133.00 · Week 16 semifinal", 9: "Week 15 loss 133.00–135.00",
          8: "Week 16 semifinal"}),
    (16, {5: "Week 16 loss 121.00–160.00", 8: "Week 16 win 160.00–121.00 · Week 17 championship"}),
    (17, {8: "Week 17 championship win 154.75–104.00", 12: "Week 17 championship loss 104.00–154.75"}),
])
def test_profile_reads_verified_round_without_simulation_or_republication(monkeypatch, week, expected):
    from tests.test_postseason_continuity import rounds, saved_state

    monkeypatch.setenv("FSFFL_BETA_USERNAME", "owner")
    monkeypatch.setenv("FSFFL_FRANCHISE_PROFILE_BETA", "1")
    state = saved_state(week, rounds())
    runtime = UserRuntimeContext("owner", state, state.teams[0].team_id, publication_generation_id="one")
    cache = Cache()
    save_profile(cache, "owner", runtime, None)
    saved = cache.records[_key("owner", runtime)].payload
    profile = load_profile(cache, "owner", runtime)
    reads = {int(t["team_id"].split(":")[-1]): t["current"] for t in profile["teams"]}
    for team, story in expected.items():
        assert reads[team]["postseason"] == story
        assert reads[team]["berth"] is reads[team]["title"] is reads[team]["trials"] is None
    assert "postseason" not in reads[3]
    assert all("postseason" not in row["current"] for row in saved["teams"])
    assert cache.writes == 1
    assert load_profile(cache, "owner", replace(runtime, publication_generation_id="two")) is None


def test_bad_bracket_never_promotes_a_clinch_to_a_win(monkeypatch):
    from tests.test_postseason_continuity import rounds, saved_state

    monkeypatch.setenv("FSFFL_BETA_USERNAME", "owner")
    monkeypatch.setenv("FSFFL_FRANCHISE_PROFILE_BETA", "1")
    bracket = rounds()
    bracket[0].update(w=9, l=5)
    state = saved_state(15, bracket)
    runtime = UserRuntimeContext("owner", state, state.teams[0].team_id, publication_generation_id="one")
    cache = Cache()
    save_profile(cache, "owner", runtime, None)
    old = cache.records[_key("owner", runtime)].payload["teams"][0]["current"]
    old.update(clinched=True, eliminated=False, label="Playoff outlook unavailable")
    profile = load_profile(cache, "owner", runtime)
    assert all("postseason" not in row["current"] for row in profile["teams"])
    assert profile["teams"][0]["current"]["label"] == "Playoff berth clinched"
    assert old["label"] == "Playoff outlook unavailable"
    assert cache.writes == 1


def _rank_test_league(runtime, future, size):
    from fsffl.state.models import LineupRequirement, RosterEntry, TeamState

    st = runtime.league_state
    rules = st.league.rules.model_copy(update={
        "team_count": size, "lineup": (LineupRequirement(slot=RosterSlot.QB, count=1),),
    })
    teams, rosters, players, rows = [], [], [], []
    for i in range(size):
        tid, pid = f"team:{i+1}", f"qb-{i}"
        teams.append(st.teams[0].model_copy(update={"team_id": tid, "display_name": f"Club {i}"}))
        roster = [RosterEntry(player_id=pid, slot=RosterSlot.QB)]
        players.append(st.players[0].model_copy(update={"player_id": pid, "full_name": pid}))
        if i in (0, size-1):
            gap = f"reserve-{i}"
            players.append(st.players[0].model_copy(update={"player_id": gap, "full_name": gap}))
            roster.append(RosterEntry(player_id=gap, slot=RosterSlot.BENCH))
        rosters.append(TeamState(team_id=tid, roster=tuple(roster)))
        for year in (2, 3):
            # Two clubs swap in the second season. Team 2 can lose a rank in
            # the rival test despite having a complete forecast itself.
            order = (3-i) if year == 3 and i in (1, 2) else i
            rows.append(future.forecasts[0].model_copy(update={
                "player_id": pid, "year_index": year, "target_season": 2025+year,
                "central_expectation": 10.0 * order,
            }))
    state = st.model_copy(update={
        "teams": tuple(teams), "players": tuple(players), "player_states": (),
        "team_states": tuple(rosters), "league": st.league.model_copy(update={"rules": rules}),
    })
    return replace(runtime, league_state=state), future.model_copy(update={"forecasts": tuple(rows)})


def test_joint_test_retains_zero_and_explains_rival_only_exposure_without_another_solve(runtime, future, monkeypatch):
    from fsffl.product import franchise_profile as fp

    rt, contract = _rank_test_league(runtime, future, 5)
    calls = []
    optimize = fp.optimize_roster_expectations

    def track(*args, **kwargs):
        calls.append(kwargs["team_id"])
        return optimize(*args, **kwargs)

    monkeypatch.setattr(fp, "optimize_roster_expectations", track)
    clubs = [team["dynasty"] for team in build_profile(rt, contract)["teams"]]
    assert len(calls) == 2 * (5 + 5 + 2)  # Base, depth and existing joint test for two clubs.
    first = clubs[0]["years"][0]
    assert (first["expected_points"], first["rank"], first["rank_from"]) == (0, 5, 2)
    assert first["starters"][0]["name"] == "qb-0" and not first["bench"]
    assert first["coverage"]["gaps"] == [dict(player_id="reserve-0", name="reserve-0",
                                              position="QB", test="starter", test_slot="QB")]
    assert clubs[-1]["years"][0]["coverage"]["gaps"][0]["test"] == "outside"
    # A tie at 30 doesn't pass the covered starter.
    assert clubs[3]["years"][0]["coverage"]["passing_team_ids"] == []
    rival = clubs[1]
    assert rival["label"] == "Stable" and rival["provisional"]
    assert rival["coverage"] == dict(own_rank_moves=False, rival_rank_moves=True, has_gaps=True, limited=False)
    assert not rival["years"][0]["coverage"]["gaps"]
    assert rival["years"][0]["coverage"]["passing_team_ids"] == ["team:1"]
    for club in clubs:
        for y in club["years"]:
            c = y["coverage"]
            assert c["league_missing"] == 2 and c["league_untested"] == 0
            assert len(c["passing_team_ids"]) == y["rank_to"] - y["rank"]


def test_thin_benchmark_incomplete_lineup_and_wrong_position_do_not_imply_confidence(runtime, future):
    rt, contract = _rank_test_league(runtime, future, 3)
    dyn = build_profile(rt, contract)["teams"][0]["dynasty"]
    assert dyn["coverage"]["limited"] and not dyn["coverage"]["own_rank_moves"]
    assert dyn["years"][0]["coverage"]["gaps"][0]["test"] == "untested"
    assert dyn["years"][0]["coverage"]["league_untested"] == 2

    from fsffl.state.models import Position
    rt, contract = _rank_test_league(runtime, future, 5)
    wrong = contract.model_copy(update={"forecasts": tuple(
        r.model_copy(update={"position": Position.TE}) if r.player_id == "qb-0" else r
        for r in contract.forecasts
    )})
    clubs = build_profile(rt, wrong)["teams"]
    assert all(t["dynasty"]["coverage"] is None for t in clubs)
    year = clubs[0]["dynasty"]["years"][0]
    assert year["rank"] is None and year["expected_points"] is None
    assert len(year["coverage"]["gaps"]) == 2
    assert all(g["test"] == "untested" and g["test_slot"] is None for g in year["coverage"]["gaps"])
    assert clubs[1]["dynasty"]["years"][0]["comparable"] == 4
    assert build_profile(rt, None)["teams"][0]["dynasty"]["years"] == []


def test_pair_coverage_groups_by_assignment_after_matching_identity_and_position(runtime, future):
    from fsffl.product.franchise_profile import _league_coverage, QUALIFIED_VERSION

    st = runtime.league_state
    qualified = future.model_copy(update={
        "forecast_model_version": QUALIFIED_VERSION,
        "forecasts": tuple(row.model_copy(update={"model_version": QUALIFIED_VERSION})
                           for row in future.forecasts),
    })
    assert _league_coverage(st, future) is None
    assert _league_coverage(st, None) is None
    assert _league_coverage(st, qualified.model_copy(update={"evaluation_season": 2025})) is None
    team = st.team_states[0]
    groups = ("STARTER", "BENCH", "IR", "TAXI", "UNROSTERED")
    for group, slot in zip(groups, (RosterSlot.QB, RosterSlot.BENCH, RosterSlot.IR, RosterSlot.TAXI, None), strict=True):
        roster = tuple(entry.model_copy(update={"slot": slot}) if entry.player_id == "qb1" else entry
                       for entry in team.roster if entry.player_id != "qb1" or slot)
        state = st.model_copy(update={"team_states": (team.model_copy(update={"roster": roster}), st.team_states[1])})
        covered = _league_coverage(state, qualified)
        assert covered["years"] == [2027, 2028]
        assert sum(v["covered"] for v in covered["groups"].values()) == 6
        assert covered["groups"][group]["covered"] == (6 if group == "BENCH" else 1)
    partial = qualified.model_copy(update={
        "forecasts": tuple(r for r in qualified.forecasts if (r.player_id, r.year_index) != ("qb1", 3)),
    })
    assert _league_coverage(state, partial)["groups"]["UNROSTERED"] == dict(covered=0, total=1)
